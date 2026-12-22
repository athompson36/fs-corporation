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
  function route(rooms, cols, rows, from, table, slot) {
    const door = r => [r.grid_x+r.width/2, r.grid_y+r.height];
    const [x,z] = door(from), [tx,tz] = door(table);
    const seat = [tx+(slot%2 ? 1 : -1)*table.width*.16,tz-table.height/2+(slot<2 ? .17 : -.17)];
    const approach = slot < 2 ? [seat] : [
      [tx+(slot%2 ? 1 : -1)*table.width*.32,tz-.27],
      [tx+(slot%2 ? 1 : -1)*table.width*.32,seat[1]],seat
    ];
    const start = [x,z-from.height/2+.065];
    const hall = z === tz ? [] : corridor(rooms,cols,rows,[Math.round(x),z],[Math.round(tx),tz]);
    const points = from.id === table.id ? [start,...approach]
      : [start,[x,z],...hall,[tx,tz],[tx,tz-.23],...approach];
    return points.map(([u,v]) => [(u-cols/2)*size,(v-rows/2)*size]);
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
  root.FSCampus = {size, layout, route, position};
})(globalThis);
