const $=s=>document.querySelector(s)
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const pct=x=>(100*x).toFixed(1)+'%'
const num=x=>Number(x.toFixed(2))
const pages=['错题订正','能力评估','专项复习','学习记录','试用反馈']
const intros=['记录解题过程，核对错因后再更新能力。','查看每次作答给六项能力带来的变化。','根据长期薄弱点和近期错因，分配这一轮的题量。','回看每次作答、错因证据和评分变化。','完成一次订正和专项练习后，告诉我们哪里需要改进。']
let s,code=localStorage.eaCode||'Demo',page=0,busy=false,result=null,manual=false,example=0,timer
const button=(action,label,style='soft')=>`<button type="button" class="${style}" data-do="${action}">${label}</button>`
const submit=label=>`<button class="primary">${label}　→</button>`
const card=html=>`<section class="card">${html}</section>`
const row=(a,b)=>`<div class="row">${a}${b}</div>`
const tag=t=>`<span class="tag">${t}</span>`
const field=(name,label,v='',required=true)=>`<label>${label}<input name="${name}" maxlength="80" value="${esc(v)}" ${required?'required':''}></label>`
const area=(name,label,v='',required=true)=>`<label>${label}<textarea name="${name}" maxlength="1200" rows="2" ${required?'required':''}>${esc(v)}</textarea></label>`
function bars(values,score=false){
 return values.map((x,i)=>`<div class="metric"><span>${s.skills[i]}</span><div class="track"><div style="width:${score?x+'%':pct(x)};background:${score&&x<100?'#f59c54':score?'#7169ed':'#179d89'}"></div></div><b>${score?num(x):pct(x)}</b></div>`).join('')
}
function side(){
 const total=s.history.length,weak=s.scores.indexOf(Math.min(...s.scores))
 return `<aside>${card(row('<h2>能力概览</h2>',tag(total+' 次作答'))+bars(s.scores,true)+
 '<p>'+ (s.scores[weak]<100?'当前优先复习 · '+s.skills[weak]:'初始 100 分表示暂无扣分，尚不能证明掌握。')+'</p>'+button('1','查看能力变化 ↗'))}
 ${card(row('<h2>专项复习</h2>',tag(s.queue.length?'剩余 '+s.queue.length+' 题':'待生成'))+
 '<p>本轮已积累 '+s.preview.batch+' 道新错题。</p>'+button('2',s.queue.length?'继续答题 →':'查看推荐计划 →','primary'))}</aside>`
}
function trace(x){
 return `<p>${esc(x.source)} · 分析用时 ${x.ms} ms</p>`+x.calls.map(c=>`<details><summary>${esc(c.model)} · ${c.status} · 权重 ${c.weight}</summary><p>${c.ms} ms · ${c.tokens??'未报告'} tokens</p><p>${esc(c.issue)}</p>${c.p?bars(c.p):''}</details>`).join('')
}
function detail(x){
 return `<div class="stem">${esc(x.stem)}</div><p>我的答案　${esc(x.answer)}　 /　参考答案　${esc(x.key)}</p>
 <p>我的过程　${esc(x.work)||'未填写'}</p>
 ${x.issue?'<div class="note">'+esc(x.issue)+'</div>':''}
 ${x.solution?'<h3>解题步骤</h3><p>'+esc(x.solution)+'</p>':''}
 ${x.p?'<h3>错因占比</h3>'+bars(x.p):''}${trace(x)}
 ${x.before?changes(x):''}`
}
function changes(x){
 return '<div class="note">'+(x.before.map((b,i)=>b===x.after[i]?'':s.skills[i]+'　'+num(b)+' → '+num(x.after[i])).filter(Boolean).join('<br>')||'能力分数保持不变')+'</div>'
}
function daily(){
 if(s.draft){
  const x=s.draft,edit=!x.correct&&(manual||!x.p)
  return card(`<form id="confirm">${row('<h2>核对订正结果</h2>',tag(x.correct?'答案正确':'答案有误'))}${detail(x)}
  ${edit?'<h3>手动校正 · 输入相对权重，自动归一化</h3><div class="three">'+s.skills.map((v,i)=>`<label>${v}<input name="p${i}" type="number" min="0" max="100" step="any" value="${x.p?num(100*x.p[i]):0}" required></label>`).join('')+'</div>'+area('issue','订正说明',x.p?x.issue:''):''}
  <div class="buttons">${button('discard','返回修改')}${x.p?button('manual',manual?'沿用原诊断':'校正占比'):''}${submit('确认记录')}</div></form>`)
 }
 const x=result||s.examples[example]||{}
 return card(`<form id="analyze">${row('<h2>录入数学题</h2>',`<select aria-label="选择示例" id="examples">${['示例 01 · 解方程','示例 02 · 折扣','示例 03 · 运算','自定义题目'].map((v,i)=>`<option value="${i}" ${example===i?'selected':''}>${v}</option>`).join('')}</select>`)}
 ${area('stem','题目',x.stem)}
 <div class="two">${field('answer','我的答案',x.answer)}${field('key',s.models?'参考答案（选填）':'参考答案',x.key,!s.models)}</div>
 ${area('work','解题过程',x.work)}
 <p>答案支持整数、有限小数和分数。${s.models?'将向已配置的模型发送本题及作答。':'离线示例附带标注，自定义题需自行核对错因。'}</p>
 <div class="buttons">${button('clear','清空')}${submit('分析错因')}</div></form>`)
}
function mastery(){
 let entries=s.history.slice(-20)
 const colors=['#5147dc','#098474','#c76420','#b2438c','#3d76b3','#81632e']
 const paths=s.skills.map((_,i)=>[entries[0]?.before[i]??100,...entries.map(h=>h.after[i])])
 const low=Math.max(0,Math.floor(Math.min(...paths.flat())/10)*10-10)
 const y=v=>24+190*(100-v)/(100-low)
 const chart=`<svg class="chart" viewBox="0 0 560 250" role="img" aria-label="最近二十次能力变化">
 ${[100,(100+low)/2,low].map(v=>`<text x="4" y="${y(v)+5}" fill="#65708a" font-size="13">${v}</text><path d="M40 ${y(v)}H540" stroke="#dfe1ec"/>`).join('')}
 ${paths.map((arr,i)=>`<polyline fill="none" stroke="${colors[i]}" stroke-width="3" points="${arr.map((v,j)=>(40+500*j/Math.max(1,entries.length))+','+y(v)).join(' ')}"/>`).join('')}
 <text x="40" y="240" font-size="13">起点</text><text x="505" y="240" font-size="13">当前</text></svg>`
 return card('<h2>最近 20 次作答</h2>'+(entries.length?chart+'<div class="row">'+s.skills.map((v,i)=>`<span style="color:${colors[i]}">● ${v}</span>`).join('')+'</div>':'<p>完成第一道题后显示趋势。</p>')+'<div class="note">答错　M × (1 − 0.2 × 错因占比)<br>专项答对　(100 + M) ÷ 2<br>日常答对或未涉及　保持原分</div>')+
 card('<h2>最近变化</h2>'+entries.slice(-5).reverse().map(x=>'<p>'+esc(x.stem)+'</p>'+changes(x)).join(''))
}
function allocation(a){
 return `<p>本轮新错题 ${a.batch} 道 · 长期权重 ${pct(a.alpha)}</p>
 <table><thead><tr><th>维度</th><th>长期</th><th>近期</th><th>推荐</th><th>题数</th></tr></thead><tbody>
 ${s.skills.map((v,i)=>`<tr><td>${v}</td><td>${a.long.length?pct(a.long[i]):'—'}</td><td>${a.recent.length?pct(a.recent[i]):'—'}</td><td>${pct(a.q[i])}</td><td><b>${a.counts[i]}</b></td></tr>`).join('')}</tbody></table>
 <p>${!a.long.length&&!a.recent.length?'暂无薄弱信息，先均匀分配诊断题。':!a.recent.length?'暂无新错题，只依据长期薄弱程度。':!a.long.length?'暂无历史扣分，只依据近期错因。':'推荐比例 = 长期权重 × 长期薄弱占比 + 其余权重 × 近期平均错因。'}题数按最大余数法分配。</p>`
}
function practice(){
 const t=s.queue[0]
 if(result?.after)return card(row('<h2>专项答题结果</h2>',tag(result.correct?'答对了':'需要复习'))+detail(result)+button('next',t?'下一题 →':'本轮完成 · 查看新计划','primary'))
 if(t)return card(`<form id="solve">${row('<h2>独立作答</h2>',tag(s.skills[t.k]+' · 剩余 '+s.queue.length+' 题'))}
 <div class="stem">${esc(t.stem)}</div>${field('answer','数值答案')}${area('work','解题过程（选填）','',false)}
 <p>提交后立即更新能力。切换到其他页面会保留本轮剩余题目。</p><div class="buttons">${submit('提交答案')}</div></form><details><summary>查看本轮计划</summary>${allocation(s.plans.at(-1))}</details>`)
 return card(`<form id="generate"><h2>复习计划</h2><div class="two"><label>题量（1–20）<input type="number" min="1" max="20" required name="n" value="6"></label>
 <label>长期权重 α<input type="number" name="alpha" min="0" max="1" step="0.01" required value="0.5"></label></div>
 <div id="allocation">${allocation(s.preview)}</div><div class="buttons">${button('preview','更新预览')}${submit('生成并开始')}</div></form>`)
}

function historyPage(){
 return card(row('<h2>作答明细 · '+s.history.length+' 次</h2>',button('export','导出个人 JSON'))+
 '<label><input style="display:inline;width:auto" type="checkbox" id="errors"> 仅看错题</label>'+
 s.history.slice().reverse().map(x=>`<details class="${x.correct?'correct':'wrong'}"><summary>${x.correct?'✓ 正确':'× 错误'} · ${x.target==null?'日常':'专项'}　${esc(x.stem)}</summary><p>${new Date(x.at*1000).toLocaleString()}</p>${detail(x)}</details>`).join('')+
 (!s.history.length?'<p>暂无作答记录。</p>':''))
}
function feedback(){
 return card(`<form id="feedback"><h2>试用评价</h2><p>本档案已提交 ${s.feedback.length} 次。1 分代表很差，5 分代表很好。</p><div class="three">
 ${['操作便利性','解析有用性','推荐匹配度'].map((v,i)=>`<label>${v}<select name="r${i}" required><option value="">请选择</option>${[1,2,3,4,5].map(j=>'<option>'+j+'</option>').join('')}</select></label>`).join('')}</div>
 ${area('comment','遇到了什么困难？希望改进什么？')}<p>自愿提交，仅保存在本机。反馈可由本机项目负责人汇总。</p><div class="buttons">${submit('保存反馈')}</div></form>`)
}
function render(){
 $('nav').innerHTML=pages.map((v,i)=>button(i,v,i===page?'active':'')).join('')
 $('#profile').textContent=code+'　⌄'
 $('#title').textContent=page?pages[page]:'数学错题订正'
 $('#intro').textContent=intros[page]
 $('#mode').textContent=s.models?s.models+' 路模型已配置':'离线模式'
 $('#app').innerHTML='<div class="grid"><div>'+[daily,mastery,practice,historyPage,feedback][page]()+'</div>'+side()+'</div>'
}
function toast(t){
 clearTimeout(timer);$('#alert').textContent=t
 timer=setTimeout(()=>$('#alert').textContent='',4300)
}
async function send(action,fields={}){
 if(busy)return
 busy=true
 const b=$('#app .primary')
 const old=b?.textContent
 if(b)b.textContent='处理中…'
 document.querySelectorAll('button,select').forEach(x=>x.disabled=true)
 try{
  const r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code,rev:s?.rev,action,...fields})})
  const data=await r.json()
  if(!r.ok)throw Error(data.error)
  if(action==='preview'){$('#allocation').innerHTML=allocation(data);return}
  result=action==='discard'?s.draft:action==='solve'?data.history.at(-1):null
  if(action==='state'&&fields.code){code=fields.code;localStorage.eaCode=code;page=0;$('dialog').close()}
  if(action==='confirm'){example=3;toast('已保存，可查看能力评估或开始专项复习。')}
  if(action==='feedback')toast('反馈已保存，谢谢！')
  manual=false;s=data;render()
 }catch(e){toast(e.message)}
 finally{if(b)b.textContent=old;busy=false;document.querySelectorAll('button,select').forEach(x=>x.disabled=false)}
}
function params(f){return {n:Number(f.n),alpha:Number(f.alpha)}}
document.addEventListener('submit',e=>{
 e.preventDefault()
 const id=e.target.id,f=Object.fromEntries(new FormData(e.target))
 if(id==='switch')return send('state',{code:f.code})
 if(id==='confirm')return send(id,{manual,p:s.skills.map((_,i)=>Number(f['p'+i])),issue:f.issue})
 if(id==='generate')return send(id,params(f))
 if(id==='feedback')return send(id,{ratings:[+f.r0,+f.r1,+f.r2],comment:f.comment})
 send(id,f)
})
document.addEventListener('change',e=>{
 if(e.target.id==='examples'){example=+e.target.value;result=null;render()}
 if(e.target.id==='errors')document.querySelectorAll('.correct').forEach(x=>x.hidden=e.target.checked)
})
document.addEventListener('click',e=>{
 const a=e.target.closest('button')?.dataset.do
 if(a===undefined||busy)return
 if(a==='profile')return $('dialog').showModal()
 if(a==='close')return $('dialog').close()
 if(a==='discard')return send(a)
 if(a==='preview')return send(a,params(Object.fromEntries(new FormData($('#generate')))))
 if(a==='export'){
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([JSON.stringify({history:s.history,plans:s.plans,feedback:s.feedback},null,2)],{type:'application/json'}))
  link.download='ErrorAgent-'+code+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1500);return
 }
 if(a==='manual')manual=!manual
 else{if(a==='clear')example=3;if(/^\d$/.test(a))page=Number(a);result=null;manual=false}
 render();window.scrollTo(0,0)
})
send('state')
