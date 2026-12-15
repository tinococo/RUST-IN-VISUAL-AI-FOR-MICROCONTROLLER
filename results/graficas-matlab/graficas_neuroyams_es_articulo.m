% Figuras en español del artículo IEEE (main_es.tex); mismos datos y diseño que graficas_neuroyams_en.m.
% No in-figure titles: in IEEE style the caption carries the title.
% Run from MATLAB R2026a: matlab -batch graficas_neuroyams_es_articulo (current folder results/graficas-matlab/).
% Output: results/graficas-matlab/articulo-es/fig_*.png
function graficas_neuroyams_es_articulo()
here = fileparts(mfilename('fullpath'));            % results/graficas-matlab
repo = fileparts(here);                              % results/
out  = fullfile(here,'articulo-es');
f3   = fullfile(repo,'fases','fase3');
modelos = ["colabnas-k2-c3","wv-anas-benalla","wv-benx13"];
nombres_modelo = ["ColabNAS-k2-c3","WV-Anas-Benalla","WV-Benx13"];
set(groot,'defaultAxesFontSize',12,'defaultAxesXTickLabelRotationMode','manual','defaultFigureColor','w','defaultAxesFontName','Times New Roman', ...
    'defaultTextFontName','Times New Roman','defaultLegendFontName','Times New Roman');

% --- Phase III data (mean of the two boots) ---
v1 = [leer(fullfile(f3,'2026-12-09-arranque1','resumen.csv')); leer(fullfile(f3,'2026-12-09-arranque2','resumen.csv'))];
v2 = [leer(fullfile(f3,'2026-12-09-v2-arranque1','resumen.csv')); leer(fullfile(f3,'2026-12-09-v2-arranque2','resumen.csv'))];
v5 = [leer(fullfile(f3,'2026-12-14-v5-arranque1','resumen.csv')); leer(fullfile(f3,'2026-12-14-v5-arranque2','resumen.csv'))];
med = @(T,motor,m) mean(T.ciclos_mediana(T.motor==motor & T.modelo==m));
C = zeros(3,5); C5ref = zeros(3,1);
for i=1:3
    m = modelos(i);
    C(i,:) = [med(v2,"tflm-esp-nn",m), med(v1,"rust-equivalente",m), med(v1,"rust-optimizado",m), med(v2,"rust-optimizado",m), med(v5,"rust-optimizado",m)];
    C5ref(i) = med(v5,"tflm-esp-nn",m);   % TFLM in the same session as v5
end
ms = C/240e3;   % cycles at 240 MHz -> ms
motores = {'TFLM+ESP-NN (C++)','Rust equivalente','Rust optimizado v1','Rust optimizado v2','Rust optimizado v5'};

% 1) latency
fig = nueva(480,360); b = bar(ms); set(gca,'YScale','log','XTickLabel',nombres_modelo,'XTickLabelRotation',0); ylabel('Latencia por imagen (ms, escala log.)')
legend(motores,'Location','northoutside','NumColumns',2,'FontSize',10); grid on; ylim([1 3000])
guardar(fig,out,'fig_latencia_motores')

% 2) ratio versus C++
fig = nueva(480,340); R = [C(:,3:4)./C(:,1), C(:,5)./C5ref]; b = bar(R); yline(1,'--k','LineWidth',1); set(gca,'XTickLabel',nombres_modelo,'XTickLabelRotation',0)
ylabel('Razón de latencia'); ylim([0 6.5])
legend(motores(3:5),'Location','northoutside','NumColumns',3,'FontSize',10); grid on
for k=1:numel(b), text(b(k).XEndPoints,b(k).YEndPoints+0.25,compose('%.2f',b(k).YData'),'HorizontalAlignment','center','FontSize',9); end
guardar(fig,out,'fig_cociente')

% 3) memory: arena and stack
m1 = leer(fullfile(f3,'2026-12-09-arranque1','memoria.csv'));
m2 = leer(fullfile(f3,'2026-12-09-v2-arranque1','memoria.csv'));
m5 = leer(fullfile(f3,'2026-12-14-v5-arranque1','memoria.csv'));
A = zeros(3,4); P = zeros(3,4);
for i=1:3
    f = @(T,motor) T(T.motor==motor & T.modelo==modelos(i),:);
    t = {f(m2,"tflm-esp-nn"), f(m1,"rust-equivalente"), f(m2,"rust-optimizado"), f(m5,"rust-optimizado")};
    for k=1:4, A(i,k)=t{k}.arena_bytes(1)/1024; P(i,k)=t{k}.pila_bytes(1); end
end
fig = nueva(480,440); tl = tiledlayout(2,1,'TileSpacing','compact');
nexttile; bar(A); set(gca,'XTickLabel',nombres_modelo,'XTickLabelRotation',0); ylabel('Arena (KiB)'); title('(a) Arena de tensores','FontWeight','normal'); grid on
lg = legend({'TFLM+ESP-NN (C++)','Rust equivalente','Rust optimizado v2','Rust optimizado v5'},'NumColumns',2,'FontSize',10); lg.Layout.Tile = 'north';
nexttile; bar(P); set(gca,'XTickLabel',nombres_modelo,'XTickLabelRotation',0); ylabel('Pila máxima (bytes)'); title('(b) Pila máxima','FontWeight','normal'); grid on
guardar(fig,out,'fig_memoria')

% 4) flash and DRAM per build
T = leer(fullfile(repo,'fases','fase2','optimizada','tamanos-b0-b3.csv'));
% B3-v2 and B3-v5: B3 plus the measured section deltas (.flash.text + .flash.rodata) of results/fases/fase2/{v2,v5}/tamanos-*.json
tr = [T.text_rodata_bytes; T.text_rodata_bytes(end)+19860; T.text_rodata_bytes(end)+19860+13580];
db = [T.data_bss_bytes; T.data_bss_bytes(end); T.data_bss_bytes(end)];
etq = [T.variante; "B3-v2"; "B3-v5"];
fig = nueva(480,360); tiledlayout(2,1,'TileSpacing','compact');
nexttile; bar(tr/1024); set(gca,'XTickLabel',etq); ylabel('Código y constantes (KiB)'); title('(a) Flash','FontWeight','normal'); grid on
nexttile; bar(db/1024); set(gca,'XTickLabel',etq); ylabel('DRAM estática (KiB)'); title('(b) DRAM estática','FontWeight','normal'); grid on
guardar(fig,out,'fig_flash_dram')

% 5) accuracy (identical across engines)
acc=zeros(3,1); lo=acc; hi=acc;
for i=1:3
    r = v5(v5.motor=="tflm-esp-nn" & v5.modelo==modelos(i),:);
    acc(i)=100*r.top1(1); lo(i)=100*r.top1_ic_inf(1); hi(i)=100*r.top1_ic_sup(1);
end
fig = nueva(480,280); bar(acc); hold on; errorbar(1:3,acc,acc-lo,hi-acc,'k.','LineWidth',1.2)
set(gca,'XTickLabel',nombres_modelo,'XTickLabelRotation',0,'FontSize',10); xlim([0.4 3.6]); ylim([0 100]); ylabel('Exactitud top-1 (%)'); grid on
text(1:3,hi+4,compose('%.1f%%',acc),'HorizontalAlignment','center','FontSize',10)
guardar(fig,out,'fig_exactitud')

% 7) and 8) Phase I: measured models (synthetic ones excluded)
M = leer(fullfile(repo,'fases','fase1','fase1-matriz-comparativa','matriz.csv'));
M = M(~contains(M.modelo,"sintetico") & ~isnan(M.invoke_ms),:);
M = sortrows(M,'invoke_ms');
fig = nueva(480,560); y = 1:height(M); v = M.invoke_ms; ps = M.arena_ubicacion=="psram";
barh(y(~ps),v(~ps)); hold on; barh(y(ps),v(ps)); set(gca,'XScale','log','YTick',y,'YTickLabel',M.modelo,'YDir','reverse','TickLabelInterpreter','none','FontSize',10)
text(v*1.08,y',compose('%.4g',v),'FontSize',9); xlim([1 6000]); grid on; xlabel('Latencia (ms, escala log.)')
legend({'Arena en RAM interna','Arena en PSRAM'},'Location','northeast','FontSize',10); guardar(fig,out,'fig_fase1_latencia')

W = M(~isnan(M.exactitud_zoo),:);
fig = nueva(480,330); ps = W.arena_ubicacion=="psram";
scatter(W.invoke_ms(~ps),100*W.exactitud_zoo(~ps),60,'filled'); hold on; scatter(W.invoke_ms(ps),100*W.exactitud_zoo(ps),60,'d','filled')
set(gca,'XScale','log'); grid on; xlim([3 900])
% Per-label placement so that no label overlaps a point or another label.
xl = W.invoke_ms*1.1; dy = zeros(height(W),1); ha = repmat("left",height(W),1);
izq = ismember(W.modelo,["wv-samy","mobilenetv2-wv"]); xl(izq) = W.invoke_ms(izq)/1.1; ha(izq) = "right";
arr = ismember(W.modelo,["wv-anas-benalla","colabnas-k8-c5"]); xl(arr) = W.invoke_ms(arr); dy(arr) = 0.55; ha(arr) = "center";
for k=1:height(W), text(xl(k),100*W.exactitud_zoo(k)+dy(k),W.modelo(k),'FontSize',9,'Interpreter','none','HorizontalAlignment',ha(k)); end
xlabel('Latencia (ms, escala log.)'); ylabel('Exactitud en Wake Vision (%)'); legend({'RAM interna','PSRAM'},'Location','southeast','FontSize',9)
guardar(fig,out,'fig_exactitud_latencia')
close all
end

function T = leer(f)
T = readtable(f,'TextType','string','Delimiter',',','VariableNamingRule','preserve');
end
function fig = nueva(w,h)
if nargin<1, w=480; h=340; end
fig = figure('Visible','off','Position',[50 50 w h],'Color','w'); theme(fig,'light');
end
function guardar(fig,out,nombre)
exportgraphics(fig,fullfile(out,[nombre '.png']),'Resolution',300);
end
