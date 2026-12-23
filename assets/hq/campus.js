/* Presentation geometry only. Architect mode always edits the original plan. */
(function (root) {
  const size = 3.4;
  function layout(plan, rooms, editing) {
    const standard = plan?.name === 'Default headquarters' && !editing && rooms.length > 6 &&
      rooms.every(r => r.width === 1 && r.height === 1) &&
      rooms.every((r,i) => r.grid_x + r.grid_y * plan.grid_cols < rooms.length) &&
      rooms.some(r => r.room_type === 'boardroom') && plan.grid_cols === 8;
    if (!standard) return {plan, rooms};
    const table = rooms.find(r => r.room_type === 'boardroom');
    const rest = rooms.filter(r => r !== table).sort((a,b) => a.grid_y-b.grid_y || a.grid_x-b.grid_x);
    const compact = rest.map((room, i) => {
      const cell = i < 5 ? i : i + 2;
      return {...room, grid_x:cell % 4, grid_y:Math.floor(cell/4)};
    });
    compact.push({...table, grid_x:1, grid_y:1, width:2, label:'Conference room'});
    return {plan:{...plan,grid_cols:4,grid_rows:Math.ceil((rooms.length+1)/4)}, rooms:compact};
  }

  // Route on cell boundaries, skipping every interior edge of a multi-cell room.
  function corridor(rooms, cols, rows, start, end) {
    const queue = [[start]];
    const visited = new Set([String(start)]);
    for (const path of queue) {
      const [x,z] = path.at(-1);
      if (x === end[0] && z === end[1]) return path;
      for (const [dx,dz] of [[1,0],[-1,0],[0,1],[0,-1]]) {
        const next = [x+dx,z+dz];
        if (next[0]<0 || next[0]>cols || next[1]<0 || next[1]>rows || visited.has(String(next))) continue;
        const mx=x+dx/2, mz=z+dz/2;
        if (rooms.some(r => mx>r.grid_x && mx<r.grid_x+r.width && mz>r.grid_y && mz<r.grid_y+r.height)) continue;
        visited.add(String(next));
        queue.push([...path,next]);
      }
    }
    return [];
  }
  function seatSpec(table, slot) {
    const cx = table.grid_x + table.width / 2;
    const cz = table.grid_y + table.height / 2;
    const pad = 0.43 / size; // matches world-3d.js hallway inset
    const innerW = Math.max(0.4, table.width - pad * 2);
    const innerD = Math.max(0.4, table.height - pad * 2);
    // Align precisely with world-3d.js conference table chairs:
    // slots 0,1 = south side facing north; slots 2,3 = north side facing south;
    // slot 4 = west end facing east; slot 5 = east end facing west.
    const idx = slot % 6;
    if (idx === 0) return { pt: [cx - innerW * 0.16, cz + innerD * 0.28], facing: 'north' };
    if (idx === 1) return { pt: [cx + innerW * 0.16, cz + innerD * 0.28], facing: 'north' };
    if (idx === 2) return { pt: [cx - innerW * 0.16, cz - innerD * 0.28], facing: 'south' };
    if (idx === 3) return { pt: [cx + innerW * 0.16, cz - innerD * 0.28], facing: 'south' };
    if (idx === 4) return { pt: [cx - innerW * 0.36, cz], facing: 'east' };
    return { pt: [cx + innerW * 0.36, cz], facing: 'west' };
  }

  function route(rooms, cols, rows, from, table, slot) {
    const door = r => [r.grid_x + r.width / 2, r.grid_y + r.height];
    const [x, z] = door(from), [tx, tz] = door(table);
    const spec = seatSpec(table, slot);
    const seat = spec.pt;
    const approach = (slot % 6) < 2 ? [seat] : [
      [tx + ((slot % 2) ? 1 : -1) * table.width * 0.32, tz - 0.24],
      [tx + ((slot % 2) ? 1 : -1) * table.width * 0.32, seat[1]],
      seat,
    ];
    const start = [x, z - from.height / 2 + 0.065];
    const hall = z === tz ? [] : corridor(rooms, cols, rows, [Math.round(x), z], [Math.round(tx), tz]);
    const points = from.id === table.id ? [start, ...approach]
      : [start, [x, z], ...hall, [tx, tz], [tx, tz - 0.23], ...approach];
    return points.map(([u, v]) => [(u - cols / 2) * size, (v - rows / 2) * size]);
  }
  function seatFacing(slot) {
    const idx = slot % 6;
    if (idx < 2) return 'north';
    if (idx < 4) return 'south';
    return idx === 4 ? 'east' : 'west';
  }
  function position(points, distance) {
    for (let i=1; i<points.length; i++) {
      const [x,z] = points[i-1], dx=points[i][0]-x, dz=points[i][1]-z;
      const len = Math.hypot(dx,dz);
      if (distance<len) return {x:x+dx*distance/len,z:z+dz*distance/len,moving:true};
      distance -= len;
    }
    const [x,z] = points.at(-1);
    return {x,z,moving:false};
  }
  root.FSCampus = {size, layout, route, position, seatFacing};
})(globalThis);
