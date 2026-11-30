# Ablación de las correlaciones inyectadas edad–ASA / IMC–ASA

Objetivo **ASA≥3**, evaluado en el mismo test real de INSPIRE. Se comparan dos muestras sintéticas de las mismas fichas (misma semilla y n): con las correlaciones inyectadas (normal) y con las correlaciones que tocan ASA puestas a cero (ablada).

- Muestra: normal n=180.142. ablada n=180.142
- Techo INSPIRE (within): **0.7535**
- TSTR normal: **0.6944** (retención sobre azar 0.7669)
- TSTR ablada: **0.7023** (retención sobre azar 0.798)
- **Caída de AUC por ablación: -0.0079** (caída de retención sobre azar: -0.0311)

## Lectura

La caída al ablar es ~0 o negativa (-0.0079 AUC), de modo que **el resultado de transferencia en ASA≥3 NO depende del supuesto inyectado**: la señal transferible proviene de las marginales reportadas (prevalencia de ASA) y de la relación indirecta de ASA con grupo/técnica/sexo, no de las correlaciones edad/IMC–ASA fijadas a mano. Que ablar incluso suba ligeramente la transferencia sugiere que forzar una correlación fija (0.30/0.15) introduce un pequeño desajuste frente a la relación real de INSPIRE.
