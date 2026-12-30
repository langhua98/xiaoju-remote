// 单独做的衣服（outfits/*.glb）：不是一个完整角色，只有新衣服的网格。先加载一套完整的模型当底子，
// 去掉它原来的衣服，再把新衣服按骨骼名字绑到同一副骨架上。骨骼、动画、脸、头发、鞋袜都用底子的。
// 小 glb 由 Robot/tools/outfit_hoodie/脚本/build.py 生成：场景的 extras.joints 是骨骼名字表，JOINTS_0 是这张表里的编号，
// 顶点放在底子的绑定姿势上（米），所以直接用底子的绑定矩阵。
import * as THREE from 'three';

// base：底子；file：新衣服；drop：整个去掉的网格；keep：只留一部分的网格（三个顶点都满足才留）
export const GARMENTS = {
  hoodie: {
    base: 'models/Yuki_outfit1.glb', file: 'outfits/hoodie.glb',
    drop: /^(ClothingUpper|Bracelet_2)$/,
    keep: {
      ClothingLower: (x, y) => y < 0.745,                                   // 只留鞋、过膝袜、腿环，去掉裙子
      Yuki_Outfit01_Body: (x, y) => { const a = Math.abs(x); return y < 0.98 || a > 0.43 || (a < 0.115 && y > 1.25); },   // 去掉袖子里的手臂，免得穿出来
    },
  },
};

/// 只留满足条件的三角形，用不到的顶点一起去掉（少算蒙皮）。返回新的几何体
export function keepTriangles(geometry, test) {
  const pos = geometry.attributes.position, index = geometry.index, n = index ? index.count : pos.count;
  const at = (i) => (index ? index.getX(i) : i), ok = new Uint8Array(pos.count);
  for (let i = 0; i < pos.count; i++) ok[i] = test(pos.getX(i), pos.getY(i), pos.getZ(i)) ? 1 : 0;
  const map = new Int32Array(pos.count).fill(-1), from = [], idx = [];
  for (let i = 0; i < n; i += 3) {
    const t = [at(i), at(i + 1), at(i + 2)];
    if (!t.every((v) => ok[v])) continue;
    for (const v of t) { if (map[v] < 0) { map[v] = from.length; from.push(v); } idx.push(map[v]); }
  }
  const out = new THREE.BufferGeometry();
  const pick = (a) => {
    const arr = new a.array.constructor(from.length * a.itemSize);
    const b = new THREE.BufferAttribute(arr, a.itemSize, a.normalized);
    for (let i = 0; i < from.length; i++) for (let c = 0; c < a.itemSize; c++) b.setComponent(i, c, a.getComponent(from[i], c));
    return b;
  };
  for (const k of Object.keys(geometry.attributes)) out.setAttribute(k, pick(geometry.attributes[k]));
  out.setIndex(new THREE.BufferAttribute(from.length > 65535 ? new Uint32Array(idx) : new Uint16Array(idx), 1));
  out.name = geometry.name;
  return out;
}

function disposeMesh(o, used) {
  o.parent.remove(o);
  o.geometry.dispose();
  for (const m of [].concat(o.material)) {
    if (used.has(m)) continue;   // 耳环和衬衫共用一张贴图，还有人用就留着
    for (const k of Object.keys(m)) if (m[k] && m[k].isTexture) { if (m[k].image && m[k].image.close) try { m[k].image.close(); } catch (e) { /* 已经关了 */ } m[k].dispose(); }
    m.dispose();
  }
}

/// 给底子换上新衣服。root：底子的场景；piece：小 glb 的场景；spec：GARMENTS 里的一项
export function dressUp(root, piece, spec) {
  const old = [], meshes = [];
  root.traverse((o) => { if (o.isMesh) (spec.drop.test(o.name) ? old : meshes).push(o); });
  const ref = meshes.find((o) => o.isSkinnedMesh);
  if (!ref) throw new Error('底子没有骨架');
  const used = new Set(meshes.flatMap((o) => o.material));
  for (const o of old) disposeMesh(o, used);
  for (const o of meshes) {
    const test = spec.keep[o.name];
    if (!test) continue;
    const g = keepTriangles(o.geometry, test);
    o.geometry.dispose();
    o.geometry = g;
  }
  // 头发偏移：新衣服比衬衫厚，垂在胸前的几缕会埋进布里，按存好的偏移量挪到布外面（offsetFor 是头发的材质名）
  const shift = [], add = [];
  piece.traverse((o) => { if (o.userData.offsetFor) shift.push(o); else if (o.isMesh) add.push(o); });
  for (const o of shift) {
    const hair = meshes.find((m) => m.material.name === o.userData.offsetFor);
    if (!hair || hair.geometry.attributes.position.count !== o.userData.count) throw new Error('头发的顶点数对不上：' + o.userData.offsetFor);
    const pos = hair.geometry.attributes.position, d = o.geometry.attributes.position, id = o.geometry.attributes._vid;
    for (let i = 0; i < id.count; i++) { const v = id.getX(i); pos.setXYZ(v, pos.getX(v) + d.getX(i), pos.getY(v) + d.getY(i), pos.getZ(v) + d.getZ(i)); }
    pos.needsUpdate = true;
    o.geometry.dispose();
  }
  const names = piece.userData.joints || [];
  const slot = names.map((n) => ref.skeleton.bones.findIndex((b) => b.name === n));
  const lost = names.filter((n, i) => slot[i] < 0);
  if (!names.length || lost.length) throw new Error('新衣服的骨骼对不上：' + (lost.join('、') || '没有骨骼名字表'));
  for (const o of add) {
    const si = o.geometry.attributes.skinIndex, sw = o.geometry.attributes.skinWeight;
    const arr = new Uint16Array(si.count * 4);
    for (let i = 0; i < si.count; i++) for (let c = 0; c < 4; c++) arr[i * 4 + c] = sw.getComponent(i, c) > 0 ? slot[si.getComponent(i, c)] : 0;
    o.geometry.setAttribute('skinIndex', new THREE.BufferAttribute(arr, 4));
    const m = new THREE.SkinnedMesh(o.geometry, o.material);
    m.name = o.name;
    m.bind(ref.skeleton, ref.bindMatrix);
    ref.parent.add(m);
  }
  return add.length;
}
