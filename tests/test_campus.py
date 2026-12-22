"""Geometry checks exercise the actual renderer's route and layout helpers."""
from pathlib import Path
import shutil
import subprocess
import unittest


class CampusTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node required")
    def test_walk_and_return_avoid_other_rooms_and_preserve_the_plan(self):
        subprocess.run(["node", "-e", """
          require('./assets/hq/campus.js');
          const assert = require('node:assert/strict');
          const {layout,route,position,size} = FSCampus;
          const plan = {name:'Default headquarters',grid_cols:8,grid_rows:6};
          const rooms = Array.from({length:14},(_,i)=>({
            id:i,grid_x:i%8,grid_y:Math.floor(i/8),width:1,height:1,room_type:i?'office':'boardroom'
          }));
          const campus = layout(plan,rooms,false);
          const table = campus.rooms.find(r=>r.id===0);
          assert.equal(table.width,2);
          assert.equal(layout(plan,rooms,true).rooms,rooms);
          assert.equal(layout({...plan,name:'Custom'},rooms,false).rooms,rooms);
          assert.equal(rooms[0].width,1);
          for (const home of campus.rooms) {
            const path = route(campus.rooms,4,4,home,table,home.id%4);
            const end = position(path,1e4);
            assert.equal(end.moving,false);
            assert.ok(Math.abs(end.x)<size && Math.abs(end.z+size/2)<size/2);
            assert.equal(position(path,0).moving,true);
            for (let d=0; d<40; d+=.05) {
              const p=position(path,d), x=p.x/size+2, z=p.z/size+2;
              assert.ok(!campus.rooms.some(r=>r!==table && r!==home &&
                x>r.grid_x+.01 && x<r.grid_x+r.width-.01 && z>r.grid_y+.01 && z<r.grid_y+r.height-.01));
            }
            assert.equal(position(path,0).x,position(path.reverse(),1e4).x);
          }
        """], cwd=Path(__file__).resolve().parents[1], check=True)
