// 打一个测试用的包（多露出几个内部变量），放在 ../out/yuki_test.js，不影响正式的 yuki.js
const path=require('path'),fs=require('fs'); const L=path.join(__dirname,'../../../../live2d'); const es=require(L+'/node_modules/esbuild');
es.buildSync({stdin:{contents:fs.readFileSync(L+'/src/main.js','utf8')+'\n;window.__T={THREE,renderer,scene,camera,frame};',resolveDir:L+'/src',sourcefile:'main_test.js',loader:'js'},bundle:true,format:'iife',target:'es2020',outfile:path.join(__dirname,'../out/yuki_test.js'),logLevel:'error'}); console.log('测试包好了');
