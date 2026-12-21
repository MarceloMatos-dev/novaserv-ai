"""Identidade visual própria: superfície editorial, navegação e componentes estáticos."""
CSS = """
<style>
.block-container {max-width:1480px;padding:3.35rem 3rem 3rem;}
[data-testid="stHeader"] {background:transparent;}
.nova-brand {display:flex;align-items:center;gap:14px;margin:0;}
.nova-mark {width:48px;height:48px;background:#132E50;border-radius:13px;display:grid;place-items:center;position:relative;flex-shrink:0;}
.nova-mark::before {content:"";position:absolute;inset:12px 9px;transform:skewY(-27deg);border-left:4px solid #FFFFFF;border-right:4px solid #FFFFFF;border-bottom:4px solid #FFFFFF;border-radius:3px;}
.nova-mark::after {content:"";width:8px;height:8px;background:#FFFFFF;position:absolute;right:9px;top:8px;border-radius:50%;}
.nova-brand-title {font-size:1.62rem;letter-spacing:-.06em;font-weight:800;color:inherit;line-height:1.08;}
.nova-brand-subtitle {font-size:.73rem;letter-spacing:.05em;opacity:.72;margin-top:.28rem;}
 .st-key-navigation {border-bottom:1px solid color-mix(in srgb,currentColor 18%,transparent);padding:6px 0 12px;margin-top:.25rem;}
.st-key-navigation button {min-height:42px;border-radius:9px;font-weight:650;padding:8px 15px;}
.st-key-navigation button[kind="secondary"] {background:transparent;border-color:transparent;}
.st-key-navigation div[data-testid="stButton"] {flex:1 1 auto;}
.st-key-navigation button[kind="secondary"]:hover {background:color-mix(in srgb,currentColor 8%,transparent);}
.nova-hero {position:relative;overflow:hidden;isolation:isolate;background:linear-gradient(112deg,#101F35 0%,#142D4C 62%,#204671 100%);color:#FFFFFF;border-radius:20px;padding:1.35rem 2rem;margin:.3rem 0 .4rem;}
.nova-hero::after {content:"";position:absolute;z-index:-1;right:-50px;top:-115px;width:360px;height:360px;border:1px solid #A2C8EA46;border-radius:50%;box-shadow:0 0 0 30px #A2C8EA13,0 0 0 63px #A2C8EA0C,0 0 0 96px #A2C8EA08;}
.nova-hero h1 {font-size:clamp(1.65rem,3.4vw,2.55rem);letter-spacing:-.055em;line-height:1.08;font-weight:800;color:#FFFFFF;margin:0;max-width:680px;}
.nova-hero p {font-size:1.03rem;color:#D9E7F3;max-width:590px;margin:.35rem 0 0;line-height:1.55;}
.nova-signal {display:inline-flex;align-items:center;gap:8px;letter-spacing:.04em;text-transform:uppercase;font-size:.69rem;font-weight:700;color:#D9E7F3;margin-bottom:8px;}
.nova-signal::before {content:"";width:8px;height:8px;background:#FFFFFF;border-radius:50%;}
.nova-login-hero {margin:1.3rem 0 .9rem;padding:2rem;}
.nova-login-hero h1 {font-size:clamp(1.8rem,3vw,2.4rem);}
.st-key-login_card {padding:1rem;max-width:100%;}
.st-key-login_card [data-testid="stForm"] {border:0;padding:0;}
.st-key-login_card button {min-height:44px;}
 .st-key-timeline {border-left:4px solid #183C61!important;}
.st-key-navstage {padding:0;}
[class*="st-key-lane_"] {border-radius:14px;padding:12px;background:color-mix(in srgb,currentColor 4%,transparent);border-top:4px solid #748797;}
.st-key-lane_EM_ANALISE {border-top-color:#C68A32;}
.st-key-lane_RESOLVIDO {border-top-color:#2B8A69;}
[class*="st-key-card_ALTA"] {border-left:4px solid #C8443C!important;}
[class*="st-key-card_NORMAL"] {border-left:4px solid #847584!important;}
[class*="st-key-card_"] {background:color-mix(in srgb,currentColor 3%,transparent);padding:12px;border:1px solid color-mix(in srgb,currentColor 15%,transparent);border-radius:10px;}
[class*="st-key-card_"] p {overflow-wrap:anywhere;}
.nova-brand-title span {color:#183C61!important;}
.nova-flow {display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:5px 0 12px}
.nova-flow-step {display:inline-block;padding:7px 12px;border-radius:7px;line-height:1.4;font-size:.82rem;font-weight:650;color:inherit;border:1px solid color-mix(in srgb,currentColor 16%,transparent)}
.nova-flow-done {background:#174e42;color:#e9fff5;border-color:#174e42;}
.nova-flow-arrow {opacity:.6;}
.st-key-demo_shortcuts {border:1px solid color-mix(in srgb,currentColor 17%,transparent);padding:14px;border-radius:12px;}
.st-key-demo_shortcuts button {min-height:44px;border-radius:9px;}

.nova-guide {border-top:3px solid #183C61;border-radius:10px;background:color-mix(in srgb,currentColor 6%,transparent);padding:1rem;color:inherit;}
.nova-guide strong {font-weight:750;}
.nova-guide p {font-size:.91rem;line-height:1.5;margin:.5rem 0;}
.nova-guide h3 {font-size:1.1rem;color:inherit;margin:0 0 .6rem;}
[data-testid="stHeading"] h1 {letter-spacing:-.05em;font-weight:760;}
[data-testid="stHeading"] h2,[data-testid="stHeading"] h3 {letter-spacing:-.035em;}
[data-testid="stMetricValue"] {font-weight:760;letter-spacing:-.05em;font-variant-numeric:tabular-nums;}
[data-testid="stMetricLabel"] {font-size:.86rem;}
[data-testid="stMetric"] {background:color-mix(in srgb,currentColor 3%,transparent);border-radius:12px;min-height:88px;}
[data-testid="stChatMessage"] {background:color-mix(in srgb,currentColor 3%,transparent);border:1px solid color-mix(in srgb,currentColor 13%,transparent);border-radius:14px;margin:.35rem 0;}
[data-testid="stText"] {white-space:pre-wrap;overflow-wrap:anywhere;font-family:inherit;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:14px;}
[data-testid="stPopover"] button {border-radius:10px;}
button[kind="primary"] {background:#183C61;border-color:#183C61;color:#fff;font-weight:650;}
button[kind="primary"]:hover {background:#102B49;border-color:#102B49;color:#fff;}
button:focus-visible,a:focus-visible,input:focus-visible,textarea:focus-visible {outline:2px solid #77A8D8;outline-offset:3px;}
@media(max-width:800px) {.block-container{padding:3.5rem 1rem 2rem;}.nova-hero{padding:1.5rem;} .st-key-navigation button{padding:7px 9px!important;}.nova-hero::after{opacity:.5;}}
</style>
"""
BRAND = """<div class="nova-brand"><span class="nova-mark" aria-hidden="true"></span>
<div><div class="nova-brand-title">novaserv<span style="color:#183C61">.</span>ai</div>
<div class="nova-brand-subtitle">OPERAÇÕES INTERNAS · SENAI CIMATEC</div></div></div>"""
HERO = """<div class="nova-hero"><div class="nova-signal">Central de operações</div>
<h1>Atendimento inteligente.<br>Decisões rastreáveis.</h1>
<p>Encontre procedimentos internos, acompanhe os chamados e monitore os resultados da operação em um só lugar.</p></div>"""
METHODS = {"VETORIAL":"Similaridade vetorial", "EXPANSAO_SEMANTICA":"Expansão semântica",
           "REGRA_DOMINIO":"Regra de domínio", "SEM_BASE":"Sem correspondência",
           "REGRA_CRITICA":"Regra crítica direta", "LEXICAL_DEMO":"Busca demonstrativa",
           "RECUPERACAO_TESTE":"Recuperação de teste"}

THEME_NAME = 'Azul-marinho'
CHART_LIGHT = '#183C61'
CHART_DARK = '#8EB9E7'
LABEL_LIGHT = '#232D39'
LABEL_DARK = '#F3F7FC'
