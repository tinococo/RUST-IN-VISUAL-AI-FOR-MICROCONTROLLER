% Gráficas de los resultados oficiales de NEUROYAMS (solo lo integrado en main; sin conteo de personas).
% Ejecutar desde MATLAB R2026a con la carpeta results/graficas-matlab/ como directorio actual
% o con: matlab -batch graficas_neuroyams
function graficas_neuroyams()
out  = fileparts(mfilename('fullpath'));          % figuras junto al script
repo = fileparts(out);                              % carpeta results/ del repositorio
f3   = fullfile(repo,'fases','fase3');
modelos = ["colabnas-k2-c3","wv-anas-benalla","wv-benx13"];
cortos  = ["colabnas-k2","anas-benalla","benx13"];
set(groot,'defaultAxesFontSize',12,'defaultFigureColor','w');

% --- datos Fase III (media de los dos arranques) ---
v1 = [leer(fullfile(f3,'2026-12-09-arranque1','resumen.csv')); leer(fullfile(f3,'2026-12-09-arranque2','resumen.csv'))];
v2 = [leer(fullfile(f3,'2026-12-09-v2-arranque1','resumen.csv')); leer(fullfile(f3,'2026-12-09-v2-arranque2','resumen.csv'))];
med = @(T,motor,m) mean(T.ciclos_mediana(T.motor==motor & T.modelo==m));
C = zeros(3,4);
for i=1:3
    m = modelos(i);
    C(i,:) = [med(v2,"tflm-esp-nn",m), med(v1,"rust-equivalente",m), med(v1,"rust-optimizado",m), med(v2,"rust-optimizado",m)];
end
ms = C/240e3;   % ciclos a 240 MHz -> ms
nombres = {'C++ (TFLM+ESP-NN)','Rust equivalente','Rust optimizado v1','Rust optimizado v2'};

% 1) latencia
fig = nueva(); b = bar(ms); set(gca,'YScale','log','XTickLabel',cortos); ylabel('Latencia por imagen (ms, escala log)')
title('Fase III: latencia en ESP32-S3 a 240 MHz'); legend(nombres,'Location','northwest'); grid on; ylim([1 2000])
for k=1:numel(b), text(b(k).XEndPoints,b(k).YEndPoints*1.12,compose('%.3g',b(k).YData'),'HorizontalAlignment','center','FontSize',9); end
guardar(fig,out,'01_latencia_fase3')

% 2) razón frente a C++
fig = nueva(); R = C(:,3:4)./C(:,1); b = bar(R); yline(1,'--k','C++'); set(gca,'XTickLabel',cortos)
ylabel('Tiempo Rust / tiempo C++  (<1 = Rust más rápido)'); title('Rust optimizado frente a C++')
legend(nombres(3:4),'Location','northeast'); grid on
for k=1:numel(b), text(b(k).XEndPoints,b(k).YEndPoints+0.12,compose('%.2f',b(k).YData'),'HorizontalAlignment','center'); end
guardar(fig,out,'02_razon_rust_cpp')

% 3) memoria: arena y pila
m1 = leer(fullfile(f3,'2026-12-09-arranque1','memoria.csv'));
m2 = leer(fullfile(f3,'2026-12-09-v2-arranque1','memoria.csv'));
A = zeros(3,3); P = zeros(3,3);
for i=1:3
    f = @(T,motor) T(T.motor==motor & T.modelo==modelos(i),:);
    t = {f(m2,"tflm-esp-nn"), f(m1,"rust-equivalente"), f(m2,"rust-optimizado")};
    for k=1:3, A(i,k)=t{k}.arena_bytes(1)/1024; P(i,k)=t{k}.pila_bytes(1); end
end
fig = nueva(1200,480); tl = tiledlayout(1,2);
nexttile; bar(A); set(gca,'XTickLabel',cortos); ylabel('Arena (KiB)'); title('Memoria de trabajo'); grid on
legend({'C++','Rust equivalente','Rust optimizado v2'},'Location','northwest')
nexttile; bar(P); set(gca,'XTickLabel',cortos); ylabel('Pila (bytes)'); title('Pila máxima'); grid on
title(tl,'Uso de memoria medido en placa'); guardar(fig,out,'03_memoria')

% 4) flash y DRAM por build
T = leer(fullfile(repo,'fases','fase2','optimizada','tamanos-b0-b3.csv'));
fig = nueva(1200,480); tiledlayout(1,2); etq = T.variante;
nexttile; bar(T.text_rodata_bytes/1024); set(gca,'XTickLabel',etq); ylabel('Flash: código + constantes (KiB)'); title('Flash por build'); grid on
nexttile; bar(T.data_bss_bytes/1024); set(gca,'XTickLabel',etq); ylabel('DRAM estática (KiB)'); title('DRAM por build'); grid on
xlabel('B0 base · B1 +TFLM · B2 +Rust equivalente · B3 +Rust optimizado v1')
guardar(fig,out,'04_flash_dram')

% 5) exactitud (idéntica entre motores)
acc=zeros(3,1); lo=acc; hi=acc;
for i=1:3
    r = v2(v2.motor=="tflm-esp-nn" & v2.modelo==modelos(i),:);
    acc(i)=100*r.top1(1); lo(i)=100*r.top1_ic_inf(1); hi(i)=100*r.top1_ic_sup(1);
end
fig = nueva(); bar(acc); hold on; errorbar(1:3,acc,acc-lo,hi-acc,'k.','LineWidth',1.2)
set(gca,'XTickLabel',cortos); ylim([0 100]); ylabel('Exactitud top-1 (%)'); grid on
text(1:3,hi+3,compose('%.1f %%',acc),'HorizontalAlignment','center')
title({'Exactitud en placa, 500 imágenes de Wake Vision (IC 95 %)','Idéntica en C++ y Rust'}); guardar(fig,out,'05_exactitud')

% 6) carrera en el LAB
base = fullfile(repo,'laboratorio','neuroyams-lab','2026-12-09-carrera-placa');
fig = nueva(1200,450); tiledlayout(1,3)
for i=1:3
    r = [leer(fullfile(base,modelos(i)+"-person",'carrera.csv')); leer(fullfile(base,modelos(i)+"-no_person",'carrera.csv'))];
    nexttile; plot(r.ms_cpp,'.-'); hold on; plot(r.ms_rust,'.-'); grid on; ylim([0 1.25*max([r.ms_cpp;r.ms_rust])])
    title(cortos(i)); xlabel('Fotograma'); ylabel('ms'); legend({'C++','Rust v2'},'Location','southeast')
end
sgtitle('Carrera C++ contra Rust en la placa (arranque en frío por fotograma)'); guardar(fig,out,'06_carrera_lab')

% 7) y 8) Fase I: modelos medidos (se excluyen los sintéticos)
M = leer(fullfile(repo,'fases','fase1','fase1-matriz-comparativa','matriz.csv'));
M = M(~contains(M.modelo,"sintetico") & ~isnan(M.invoke_ms),:);
M = sortrows(M,'invoke_ms');
fig = nueva(1000,850); y = 1:height(M); v = M.invoke_ms; ps = M.arena_ubicacion=="psram";
barh(y(~ps),v(~ps)); hold on; barh(y(ps),v(ps)); set(gca,'XScale','log','YTick',y,'YTickLabel',M.modelo,'YDir','reverse','TickLabelInterpreter','none')
text(v*1.08,y',compose('%.4g ms',v),'FontSize',9); xlim([1 4000]); grid on; xlabel('Latencia (ms, escala log)')
legend({'Arena en RAM interna','Arena en PSRAM'},'Location','northeast'); title('Fase I: latencia con TFLM+ESP-NN en ESP32-S3'); guardar(fig,out,'07_fase1_latencia')

W = M(~isnan(M.exactitud_zoo),:);
fig = nueva(1000,620); ps = W.arena_ubicacion=="psram";
scatter(W.invoke_ms(~ps),100*W.exactitud_zoo(~ps),60,'filled'); hold on; scatter(W.invoke_ms(ps),100*W.exactitud_zoo(ps),60,'d','filled')
set(gca,'XScale','log'); grid on; xlim([3 900])
dy = zeros(height(W),1); dy(W.modelo=="wv-samy") = -0.3; dy(W.modelo=="wv-anas-benalla") = 0.35; dy(W.modelo=="wv-benx13") = -0.25;
text(W.invoke_ms*1.06,100*W.exactitud_zoo+dy,W.modelo,'FontSize',9,'Interpreter','none')
xlabel('Latencia (ms, escala log)'); ylabel('Exactitud Wake Vision (%)'); legend({'RAM interna','PSRAM'},'Location','southeast')
title('Fase I: exactitud frente a latencia (detección de persona sí/no)'); guardar(fig,out,'08_fase1_exactitud_latencia')

% 9) Nano-U: motor Rust de los autores frente a TFLM (valores de contraste-p1-p6.csv)
fig = nueva(); v = [106.09 579 548]; b = bar(v); set(gca,'XTickLabel',{'TFLM+ESP-NN (C++)','Rust autores, flash 40 MHz','Rust autores, flash 80 MHz'})
ylabel('ms por imagen'); ylim([0 680]); grid on; text(b.XEndPoints,v+18,compose('%.4g ms',v'),'HorizontalAlignment','center')
title('Nano-U en ESP32-S3'); guardar(fig,out,'09_nanou_motores')
close all
end

function T = leer(f)
T = readtable(f,'TextType','string','Delimiter',',','VariableNamingRule','preserve');
end
function fig = nueva(w,h)
if nargin<1, w=900; h=520; end
fig = figure('Visible','off','Position',[50 50 w h],'Color','w'); theme(fig,'light');
end
function guardar(fig,out,nombre)
exportgraphics(fig,fullfile(out,[nombre '.png']),'Resolution',220);
set(fig,'Visible','on'); savefig(fig,fullfile(out,[nombre '.fig'])); set(fig,'Visible','off');
end
