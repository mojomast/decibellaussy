import * as vscode from 'vscode';
import { execFile } from 'child_process';
import * as path from 'path';

export function activate(context: vscode.ExtensionContext) {
  context.subscriptions.push(
    vscode.commands.registerCommand('decibella.openPlanner', () => openPlanner(context)),
    vscode.commands.registerCommand('decibella.generateSampleReport', async () => generateSampleReport(context))
  );
}

function openPlanner(context: vscode.ExtensionContext) {
  const panel = vscode.window.createWebviewPanel(
    'decibellaPlanner',
    'Decibella Noise-Dose Planner',
    vscode.ViewColumn.One,
    { enableScripts: true, retainContextWhenHidden: true }
  );
  panel.webview.html = getPlannerHtml();
}

async function generateSampleReport(context: vscode.ExtensionContext) {
  const fixture = context.asAbsolutePath(path.join('fixtures', 'sample-plan.json'));
  const cli = context.asAbsolutePath(path.join('python', 'decibella', 'cli.py'));
  execFile('python3', [cli, fixture, '--pretty'], { cwd: context.extensionPath }, async (error, stdout, stderr) => {
    if (error) {
      vscode.window.showErrorMessage(`Decibella report failed: ${stderr || error.message}`);
      return;
    }
    const doc = await vscode.workspace.openTextDocument({ language: 'json', content: stdout });
    await vscode.window.showTextDocument(doc, vscode.ViewColumn.Beside);
  });
}

function getPlannerHtml(): string {
  const nonce = String(Date.now());
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Decibella</title>
<style>
  :root { color-scheme: light dark; }
  body { font-family: var(--vscode-font-family); margin: 0; padding: 1rem; line-height: 1.45; }
  h1 { margin-top: 0; }
  .grid { display: grid; gap: .75rem; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }
  label { display: flex; flex-direction: column; gap: .25rem; font-weight: 600; }
  input, select, button, textarea { font: inherit; padding: .45rem; border-radius: 4px; border: 1px solid var(--vscode-input-border); background: var(--vscode-input-background); color: var(--vscode-input-foreground); }
  button { cursor: pointer; background: var(--vscode-button-background); color: var(--vscode-button-foreground); border: 0; margin-right: .5rem; }
  table { width: 100%; border-collapse: collapse; margin-top: 1rem; }
  th, td { border-bottom: 1px solid var(--vscode-panel-border); padding: .45rem; text-align: left; vertical-align: top; }
  .meter { height: 1.25rem; background: var(--vscode-editorWidget-background); border-radius: 999px; overflow: hidden; border: 1px solid var(--vscode-panel-border); }
  .bar { height: 100%; width: 0; transition: width .2s; }
  .green { background: #2ea043; } .yellow { background: #d29922; } .red { background: #f85149; } .symptom { background: #bc8cff; }
  .card { border: 1px solid var(--vscode-panel-border); border-radius: 8px; padding: .8rem; margin: .8rem 0; }
  .small { font-size: .9em; opacity: .85; }
</style>
</head>
<body>
  <h1>Decibella</h1>
  <p>Local conservative noise-dose planner using an 85 dBA / 8 hour anchor and a 3 dB exchange rate. Not diagnosis, calibrated measurement, medical advice, or workplace compliance.</p>
  <section class="card">
    <div class="grid">
      <label>Activity <input id="activity" value="concert"></label>
      <label>Preset
        <select id="preset">
          <option value="">Manual dBA</option><option>commute</option><option>gym class</option><option>headphones loud</option><option selected>concert</option><option>club</option><option>sports venue</option><option>power tool</option><option>yard equipment</option><option>fireworks nearby</option>
        </select>
      </label>
      <label>dBA <input id="dba" type="number" min="40" max="130" step="1" placeholder="100"></label>
      <label>Minutes <input id="minutes" type="number" min="0" step="1" value="60"></label>
      <label>Protection
        <select id="protection"><option>none</option><option>foam plugs</option><option selected>filtered musician plugs</option><option>earmuffs</option><option>plugs + muffs</option><option>anc headphones</option></select>
      </label>
      <label>Fit
        <select id="fit"><option>poor</option><option selected>uncertain</option><option>okay</option><option>good</option><option>excellent</option></select>
      </label>
      <label>Worn fraction <input id="worn" type="number" min="0" max="1" step="0.1" value="0.9"></label>
    </div>
    <label><input id="impulse" type="checkbox"> Impulse/blast source (fireworks, firearm, siren, impact)</label>
    <label><input id="ringing" type="checkbox"> Ringing after exposure</label>
    <label><input id="pain" type="checkbox"> Pain / sudden change / one-sided / vertigo red flag</label>
    <p><button id="add">Add exposure</button><button id="sample">Load sample day</button><button id="clear">Clear</button></p>
  </section>
  <section class="card">
    <h2 id="state">Green — 0%</h2><div class="meter"><div id="bar" class="bar green"></div></div>
    <p id="summary"></p><ul id="recs"></ul>
  </section>
  <table><thead><tr><th>Activity</th><th>dBA</th><th>Min</th><th>Protection</th><th>Dose</th><th>Mechanism</th></tr></thead><tbody id="rows"></tbody></table>
<script nonce="${nonce}">
const presets = {"commute":88,"gym class":94,"headphones loud":92,"concert":100,"club":101,"sports venue":96,"power tool":102,"yard equipment":98,"fireworks nearby":120};
const prot = {"none":0,"foam plugs":12,"filtered musician plugs":9,"earmuffs":15,"plugs + muffs":20,"anc headphones":4};
const fit = {"poor":0.35,"uncertain":0.55,"okay":0.75,"good":0.9,"excellent":1};
let events = [];
function dose(level, minutes){ return (minutes/480)*100*Math.pow(2,(level-85)/3); }
function eventDose(e){ const a=(prot[e.protection]||0)*(fit[e.fit]||0.55); const worn=Math.max(0,Math.min(1,e.worn)); return dose(e.dba-a,e.minutes*worn)+dose(e.dba,e.minutes*(1-worn)); }
function state(total, red, impulse){ if(red) return 'symptom boundary'; if(impulse) return 'impulse caution'; if(total<50) return 'green'; if(total<=100) return 'yellow'; return 'red'; }
function add(){ const preset=document.getElementById('preset').value; const manual=parseFloat(document.getElementById('dba').value); const dba=preset ? presets[preset] : (isFinite(manual)?manual:85); events.push({activity:document.getElementById('activity').value||preset||'custom', dba, minutes:parseFloat(document.getElementById('minutes').value)||0, protection:document.getElementById('protection').value, fit:document.getElementById('fit').value, worn:parseFloat(document.getElementById('worn').value)||0, impulse:document.getElementById('impulse').checked || dba>=115, ringing:document.getElementById('ringing').checked, red:document.getElementById('pain').checked}); render(); }
function render(){ const enriched=events.map(e=>({...e,dose:eventDose(e)})).sort((a,b)=>b.dose-a.dose); const total=enriched.reduce((s,e)=>s+e.dose,0); const hasRed=enriched.some(e=>e.red); const hasImpulse=enriched.some(e=>e.impulse); const s=state(total,hasRed,hasImpulse); const cls=s==='green'?'green':s==='yellow'?'yellow':s==='red'?'red':'symptom'; document.getElementById('bar').className='bar '+cls; document.getElementById('bar').style.width=Math.min(100,total)+'%'; document.getElementById('state').textContent=s.toUpperCase()+' — '+total.toFixed(1)+'% daily dose'; document.getElementById('summary').textContent=enriched[0] ? 'Dominant contributor: '+enriched[0].activity+'. Changing this exposure gives the biggest dose reduction.' : 'Add activities to build a daily noise-dose budget.'; document.getElementById('rows').innerHTML=enriched.map(e=>'<tr><td>'+e.activity+'</td><td>'+e.dba.toFixed(0)+'</td><td>'+e.minutes+'</td><td>'+e.protection+' ('+((prot[e.protection]||0)*(fit[e.fit]||0.55)).toFixed(1)+' dBA credited)</td><td>'+e.dose.toFixed(1)+'%</td><td>3 dB exchange: each +3 dB doubles dose; worn fraction and fit limit protection credit.</td></tr>').join(''); const recs=[]; if(hasRed) recs.push('Symptom boundary: stop stacking loud exposure and seek professional guidance for pain, sudden change, one-sided symptoms, vertigo, or persistent ringing.'); if(hasImpulse) recs.push('Impulse/blast noise is outside ordinary dose optimization; prioritize avoidance, distance, and authoritative protection guidance.'); recs.push(total>100?'Over conservative daily budget: skip the next loud stop or reduce dBA/duration/protection uncertainty.': total>=50?'Yellow zone: keep the rest of the day quiet and avoid stacking another 85+ dBA activity.':'Green zone if later noise stays limited.'); if(enriched.some(e=>e.ringing)) recs.push('Ringing after noise is a warning sign; plan quiet recovery and monitor persistence.'); recs.push('Mechanism: Decibella uses an 85 dBA / 8 h anchor with a 3 dB exchange rate.'); document.getElementById('recs').innerHTML=recs.map(r=>'<li>'+r+'</li>').join(''); }
document.getElementById('add').addEventListener('click', add); document.getElementById('clear').addEventListener('click', ()=>{events=[]; render();}); document.getElementById('sample').addEventListener('click', ()=>{events=[{activity:'commute',dba:88,minutes:45,protection:'anc headphones',fit:'okay',worn:.8},{activity:'gym class',dba:94,minutes:50,protection:'none',fit:'uncertain',worn:0},{activity:'concert',dba:100,minutes:120,protection:'filtered musician plugs',fit:'good',worn:.9,ringing:true}]; render();}); render();
</script>
</body></html>`;
}

export function deactivate() {}
