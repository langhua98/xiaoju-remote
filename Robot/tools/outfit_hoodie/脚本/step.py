import os,traceback
exec(open(os.path.join(W,'lib_md.py'),encoding='utf8').read())
utility_api.NewProject(); avatar2('avatar_skirt.obj'); a=load_set('skirt',10.)
for n in ('WbF','WbB'): pattern_api.SetPatternFreeze(a[n],True)
utility_api.Simulate(16); export('sk.obj'); stat('sk.obj')
for n in a: pattern_api.SetPatternFreeze(a[n],True)
b=load_set('hoodie',13.,base=4)
utility_api.Simulate(90); export('all.obj'); stat('all.obj')
print('保存',export_api.ExportZPrjW(os.path.join(W,'yuki_hoodie.zprj'),True))
