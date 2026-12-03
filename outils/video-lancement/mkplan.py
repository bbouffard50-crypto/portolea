import json,sys
# mkplan.py <sortie.json> <fmt> <times-json|"all"> <out_pattern> [fps] [duree]
out,fmt,times,pat=sys.argv[1:5]
h=1920 if fmt=="vert" else 1080
if times=="all":
    fps=int(sys.argv[5]); d=float(sys.argv[6]); n=int(d*fps); js="window.__ok=false;window.rendre({k}/%d)"%fps
else:
    T=json.loads(times); n=len(T); js="window.__ok=false;window.rendre(%s[{k}])"%json.dumps(T)
json.dump({"w":1080,"h":h,"offline":True,"shots":[{"url":"http://127.0.0.1:8766/compose.html?fmt="+fmt,"delay":500,
  "frames":{"count":n,"js_t":js,"wait_js":"window.__ok","out_pattern":pat}}]},open(out,"w"))
