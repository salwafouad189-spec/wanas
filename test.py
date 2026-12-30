<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ونس</title>
<link rel="manifest" href="manifest.json">
<link rel="icon" href="Wanas.png">
<link rel="apple-touch-icon" href="Wanas.png">
<meta name="apple-mobile-web-app-title" content="ونس">
<meta name="apple-mobile-web-app-capable" content="yes">
<style>
html,body{margin:0;height:100%;font-family:sans-serif}
body{display:flex;flex-direction:column}
#bar{padding:8px;text-align:center;background:#eef6ff;color:#123}
st.markdown("<style>button{font-size:16px;padding:8px 16px;border:0;border-radius:20px;background:#1565c0;color:#fff}</style>", unsafe_allow_html=True)
iframe{flex:1;border:0;width:100%}
</style>
</head>
<body>
<div id="bar">
st.markdown('<button id="install">📲 حمّل تطبيق ونس</button>', unsafe_allow_html=True)  <div id="help" hidden>أندرويد: دوس ⋮ ثم «إضافة إلى الشاشة الرئيسية». آيفون: دوس زرار المشاركة ثم «إضافة إلى الشاشة الرئيسية».</div>
</div>
<iframe src="https://iqm3m9eoepjhtg6hehwahe.streamlit.app/?embed=true" allow="microphone; autoplay" title="Wanas"></iframe>
<script>
let prompt_ = null;
const bar = document.getElementById("bar");
if (matchMedia("(display-mode: standalone)").matches || navigator.standalone) bar.hidden = true;
addEventListener("beforeinstallprompt", e => { e.preventDefault(); prompt_ = e; });
addEventListener("appinstalled", () => { bar.hidden = true; });
document.getElementById("install").onclick = () => {
  if (prompt_) { prompt_.prompt(); prompt_ = null; }
  else document.getElementById("help").hidden = false;
};
</script>
</body>
</html>
