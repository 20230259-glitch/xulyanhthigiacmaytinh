let currentImage = null, currentFilename = "Ảnh đầu vào", currentResult = null, batchRows = [], chart = null;
const $ = id => document.getElementById(id);
const methodNames = {ideal:"Ideal",gaussian:"Gaussian",butterworth:"Butterworth",mean:"Trung bình"};
function showPage(name){
 document.querySelectorAll(".page").forEach(p=>p.classList.remove("active"));
 $("page-"+name).classList.add("active");
 document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.page===name));
 if(name==="history") loadHistory();
 if(name==="stats") renderStats();
 if(name==="defense") renderDefense();
}
document.querySelectorAll(".nav-item").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.page)));
document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.go)));
document.querySelectorAll("[data-method-tab]").forEach(b=>b.addEventListener("click",()=>{
 document.querySelectorAll("[data-method-tab]").forEach(x=>x.classList.toggle("active",x===b));
 const spatial=b.dataset.methodTab==="spatial";
 $("frequencyControls").hidden=spatial; $("spatialControls").hidden=!spatial;
}));
$("d0").addEventListener("input",()=> $("d0Value").value=$("d0").value);
$("order").addEventListener("input",()=> $("orderValue").value=$("order").value);
$("noiseAmount").addEventListener("input",()=> $("noiseValue").value=Number($("noiseAmount").value).toFixed(2));
document.querySelectorAll('input[name="method"],input[name="kernel"]').forEach(i=>i.addEventListener("change",()=>{
 document.querySelectorAll(".filter-option").forEach(x=>x.classList.toggle("active",x.contains(i) && i.checked));
}));
async function api(url,options={}){const r=await fetch(url,options);const data=await r.json();if(!r.ok)throw new Error(data.error||"Có lỗi xảy ra.");return data}
function setImage(url,filename,width,height){
 currentImage=url;currentFilename=filename||"Ảnh đầu vào";
 $("selectedFile").textContent=currentFilename;
 $("imageDimensions").textContent=`${width||"—"} × ${height||"—"} px`;
 $("inputStage").innerHTML=`<img src="${url}" alt="Ảnh đầu vào">`;
 $("compareInput").innerHTML=`<img src="${url}" alt="Ảnh gốc chưa nhiễu">`;
 $("noiseStage").innerHTML='<div class="empty-state">Chưa tạo nhiễu</div>';
 $("outputStage").innerHTML='<div class="empty-state">Chưa thực hiện lọc</div>';
 $("compareNoise").textContent="Chưa tạo nhiễu";
 $("compareOutput").textContent="Chưa có kết quả";
 $("outputDescription").textContent="Ảnh nhiễu sẽ được đưa qua bộ lọc đã chọn.";
}
$("fileInput").addEventListener("change",async e=>{
 const file=e.target.files[0];if(!file)return;
 const fd=new FormData();fd.append("image",file);
 $("processMessage").textContent="Đang tải ảnh...";
 try{const d=await api("/api/upload",{method:"POST",body:fd});setImage(d.image,d.filename,d.width,d.height);$("processMessage").textContent="";}catch(err){$("processMessage").textContent=err.message}
});
document.querySelectorAll(".sample").forEach(b=>b.addEventListener("click",async()=>{
 try{const d=await api("/api/sample/"+b.dataset.sample);setImage(d.image,d.filename,d.width,d.height);$("processMessage").textContent="Đã chọn ảnh mẫu.";}catch(e){$("processMessage").textContent=e.message}
}));
const drop=$("dropzone");
drop.addEventListener("dragover",e=>{e.preventDefault();drop.classList.add("drag")});
drop.addEventListener("dragleave",()=>drop.classList.remove("drag"));
drop.addEventListener("drop",e=>{e.preventDefault();drop.classList.remove("drag");const f=e.dataTransfer.files[0];if(f){const dt=new DataTransfer();dt.items.add(f);$("fileInput").files=dt.files;$("fileInput").dispatchEvent(new Event("change"));}});
function selectedMethod(){return document.querySelector('input[name="method"]:checked')?.value||"gaussian"}
function selectedKernel(){return Number(document.querySelector('input[name="kernel"]:checked')?.value||3)}
function settings(){const spatial=$("spatialControls").hidden===false;return {image:currentImage,filename:currentFilename,noise:$("noiseType").value,noise_amount:Number($("noiseAmount").value),method:spatial?"mean":selectedMethod(),d0:Number($("d0").value),order:Number($("order").value),kernel:selectedKernel()}}
function renderMetrics(m){$("mPsnr").textContent=m.psnr;$("mSsim").textContent=m.ssim;$("mStd").textContent=m.std;$("mLap").textContent=m.laplacian}
function makeConclusion(m,method){
 let detail=methodNames[method]||method;
 let quality=m.ssim>=.9?"mức tương đồng cấu trúc cao":m.ssim>=.75?"mức tương đồng cấu trúc khá":"mức thay đổi cấu trúc tương đối lớn";
 return `Phương pháp ${detail} cho PSNR ${m.psnr} dB và SSIM ${m.ssim}. Kết quả cho thấy ${quality}. Độ sắc nét Laplacian là ${m.laplacian}; cần quan sát ảnh trực quan vì chỉ số này có thể tăng do cả chi tiết lẫn nhiễu.`;
}
$("processBtn").addEventListener("click",async()=>{
 if(!currentImage){$("processMessage").textContent="Vui lòng tải ảnh hoặc chọn ảnh mẫu trước.";return}
 const btn=$("processBtn");btn.disabled=true;btn.textContent="Đang xử lý...";
 try{
  const d=await api("/api/process",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(settings())});
  currentResult=d;
  // Giữ ảnh gốc ở nguyên trạng; ảnh nhiễu và ảnh kết quả là hai bản riêng biệt.
  $("inputStage").innerHTML=`<img src="${d.original||currentImage}" alt="Ảnh gốc chưa nhiễu">`;
  $("noiseStage").innerHTML=`<img src="${d.input}" alt="Ảnh sau khi tạo nhiễu">`;
  $("outputStage").innerHTML=`<img src="${d.output}" alt="Ảnh sau khi lọc">`;
  $("compareInput").innerHTML=`<img src="${d.original||currentImage}" alt="Ảnh gốc chưa nhiễu">`;
  $("compareNoise").innerHTML=`<img src="${d.input}" alt="Ảnh sau khi tạo nhiễu">`;
  $("compareOutput").innerHTML=`<img src="${d.output}" alt="Ảnh sau khi lọc">`;
  const cfg=settings();
  const noiseLabel=cfg.noise==="none"?"Không thêm nhiễu":(cfg.noise==="gaussian"?`Nhiễu Gaussian (mức ${cfg.noise_amount})`:`Nhiễu Salt & Pepper (mức ${cfg.noise_amount})`);
  const filterLabel=methodNames[d.record.method]||d.record.method;
  const filterDetail=d.record.method==="mean"?`Bộ lọc trung bình ${d.record.kernel} × ${d.record.kernel}`:
    `Bộ lọc thông thấp ${filterLabel} (D₀=${d.record.d0}${d.record.method==="butterworth"?`, bậc n=${d.record.order}`:""})`;
  $("outputDescription").textContent=`Đầu vào: ${noiseLabel}. Phương pháp: ${filterDetail}.`;
  $("methodSummary").textContent=`${filterDetail} · ${noiseLabel} · ${d.dimensions.width} × ${d.dimensions.height} px`;
  $("downloadResult").href=d.output;$("downloadResult").hidden=false;
  renderMetrics(d.metrics);$("conclusion").textContent=makeConclusion(d.metrics,d.record.method);
  if(d.spectrum){$("spectrumStage").innerHTML=`<img src="${d.spectrum}" alt="Phổ Fourier">`;$("maskStage").innerHTML=`<img src="${d.mask}" alt="Mặt nạ lọc">`;}
  else{$("spectrumStage").textContent="Không áp dụng cho lọc miền không gian.";$("maskStage").textContent="Không áp dụng cho lọc miền không gian."}
  $("processMessage").textContent="Xử lý thành công. Kết quả đã được lưu vào lịch sử.";
 }catch(e){$("processMessage").textContent=e.message}
 finally{btn.disabled=false;btn.textContent="▶　Xử lý ảnh"}
});
async function runBatch(){
 if(!currentImage){alert("Vui lòng tải ảnh hoặc chọn ảnh mẫu trước.");return}
 const buttons=[$("batchBtn"),$("runBatchStats")];buttons.forEach(b=>{if(b){b.disabled=true;b.textContent="Đang chạy thử nghiệm..."}});
 try{
  const d=await api("/api/batch",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(settings())});
  batchRows=d.rows;renderBatch();showPage("stats");renderDefense();
 }catch(e){alert(e.message)}
 finally{if($("batchBtn")){$("batchBtn").disabled=false;$("batchBtn").textContent="Chạy thử nghiệm hàng loạt"}if($("runBatchStats")){$("runBatchStats").disabled=false;$("runBatchStats").textContent="＋ Chạy thử nghiệm"}}
}
$("batchBtn").addEventListener("click",runBatch);$("runBatchStats").addEventListener("click",runBatch);
function renderBatch(){
 const html=batchRows.map(r=>`<tr><td>${methodNames[r.method]}</td><td>${r.parameter}</td><td>${r.metrics.std}</td><td>${r.metrics.laplacian}</td><td>${r.metrics.psnr}</td><td>${r.metrics.ssim}</td></tr>`).join("");
 $("compareTable").innerHTML=html||'<tr><td colspan="6" class="empty-cell">Chưa có dữ liệu.</td></tr>';
 $("statsTable").innerHTML=html||'<tr><td colspan="6" class="empty-cell">Chưa có dữ liệu.</td></tr>';
 renderStats();
}
function renderDefense(){
 const body=$("defenseTable"), gallery=$("defenseGallery"), summary=$("defenseSummary");
 if(!batchRows.length){body.innerHTML='<tr><td colspan="7" class="empty-cell">Chưa có dữ liệu. Chạy thử nghiệm hàng loạt để tạo minh chứng.</td></tr>';return;}
 const bestP=[...batchRows].sort((a,b)=>Number(b.metrics.psnr)-Number(a.metrics.psnr))[0];
 const bestS=[...batchRows].sort((a,b)=>Number(b.metrics.ssim)-Number(a.metrics.ssim))[0];
 body.innerHTML=batchRows.map(r=>{
   const notes=[];
   if(r===bestP)notes.push("PSNR cao nhất"); if(r===bestS)notes.push("SSIM cao nhất");
   if(!notes.length) notes.push(Number(r.metrics.psnr)>=30?"Sai số tương đối thấp trong lượt thử":"Đối chiếu thêm ảnh trực quan");
   return `<tr><td><b>${methodNames[r.method]}</b></td><td>${r.parameter}</td><td>${r.metrics.psnr} dB</td><td>${r.metrics.ssim}</td><td>${r.metrics.std}</td><td>${r.metrics.laplacian}</td><td>${notes.join(" · ")}</td></tr>`;
 }).join("");
 summary.innerHTML=`<b>Đọc kết quả:</b> PSNR cao nhất: ${methodNames[bestP.method]} (${bestP.parameter}) = ${bestP.metrics.psnr} dB. SSIM cao nhất: ${methodNames[bestS.method]} (${bestS.parameter}) = ${bestS.metrics.ssim}. Hai vị trí này có thể khác nhau. STD và Laplacian được giữ ở dạng chỉ số mô tả, không xếp hạng tốt/xấu độc lập. Kết luận chỉ áp dụng cho ảnh và điều kiện nhiễu của lượt thử nghiệm này.`;
 gallery.innerHTML=batchRows.map(r=>`<div class="defense-shot"><img src="${r.image}" alt="${methodNames[r.method]} ${r.parameter}" loading="lazy"><div><b>${methodNames[r.method]} · ${r.parameter}</b><small>PSNR ${r.metrics.psnr} dB · SSIM ${r.metrics.ssim}</small></div></div>`).join("");
}
function renderStats(){
 const rows=batchRows;
 $("statCount").textContent=rows.length;
 if(!rows.length)return;
 const bestP=[...rows].sort((a,b)=>b.metrics.psnr-a.metrics.psnr)[0],bestS=[...rows].sort((a,b)=>b.metrics.ssim-a.metrics.ssim)[0];
 $("statPsnr").textContent=bestP.metrics.psnr+" dB";$("statSsim").textContent=bestS.metrics.ssim;
 $("statsConclusion").textContent=`Trong tập thử nghiệm hiện tại, PSNR cao nhất thuộc về ${methodNames[bestP.method]} (${bestP.parameter}) với ${bestP.metrics.psnr} dB; SSIM cao nhất thuộc về ${methodNames[bestS.method]} (${bestS.parameter}) với ${bestS.metrics.ssim}. Kết luận này chỉ đúng với ảnh và mức nhiễu đang thử nghiệm; cần đối chiếu ảnh đầu ra trước khi chọn phương pháp phù hợp.`;
 const ctx=$("psnrChart");if(chart)chart.destroy();
 chart=new Chart(ctx,{type:"bar",data:{labels:rows.map(r=>`${methodNames[r.method]} ${r.parameter}`),datasets:[{label:"PSNR (dB)",data:rows.map(r=>r.metrics.psnr),backgroundColor:"#2b7cf0",borderRadius:5}]},options:{responsive:true,plugins:{legend:{display:true}},scales:{y:{beginAtZero:true}}}});
}
async function loadHistory(){
 try{const d=await api("/api/history");const rows=d.items;
 $("historyTable").innerHTML=rows.length?rows.map(r=>`<tr><td>${r.time}</td><td>${escapeHtml(r.filename||"—")}</td><td>${methodNames[r.method]||r.method}</td><td>${r.metrics?.psnr??"—"}</td><td>${r.metrics?.ssim??"—"}</td><td><button class="delete-btn" data-delete="${r.id}">Xóa</button></td></tr>`).join(""):'<tr><td colspan="6" class="empty-cell">Chưa có lịch sử xử lý.</td></tr>';
 document.querySelectorAll("[data-delete]").forEach(b=>b.addEventListener("click",async()=>{if(confirm("Xóa bản ghi lịch sử này?")){await api("/api/history/"+b.dataset.delete,{method:"DELETE"});loadHistory()}}));
 }catch(e){$("historyTable").innerHTML=`<tr><td colspan="6">${e.message}</td></tr>`}
}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
$("refreshHistory").addEventListener("click",loadHistory);
$("printReport").addEventListener("click",()=>window.print());
