// 用 App 里的卡通渲染截图。先在 Robot/live2d 里跑 python3 -m http.server 8123，并装好 playwright 和 chromium
// node shot.cjs <outfit> <输出前缀> <截图列表 JSON>  shots: {n,anim?,t?,msgs?[],wait?}
const { chromium } = require('playwright');
const [,, outfit, prefix, js, q=''] = process.argv;
(async()=>{
  const b = await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
  const p = await b.newPage({viewport:{width:540,height:960}});
  p.on('console',m=>{ if(m.type()==='error'||m.type()==='warning') console.log('[c]',m.text().slice(0,200)); }); p.on('pageerror',e=>console.log('[err]',e.message));
  await p.goto(`http://127.0.0.1:8123/index.html?demo=0&fidget=0&tex=2048&outfit=${outfit}${q}`);
  await p.waitForFunction(()=>window.YunlaiFace&&window.YunlaiFace.get().loaded,null,{timeout:180000});
  await p.waitForTimeout(1500);
  for(const s of JSON.parse(js)){
    for(const m of s.msgs||[]) await p.evaluate(m=>window.YunlaiFace.apply(m),m);
    if(s.anim) await p.evaluate(([a,t])=>window.YunlaiFace._pose(a,t),[s.anim,s.t]);
    await p.waitForTimeout(s.wait||2500);
    await p.screenshot({path:`${prefix}_${s.n}.png`});
  }
  await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
