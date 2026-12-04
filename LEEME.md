# Pizarra Almería (app personal)

App para ver cada día los precios de las subastas de las alhóndigas de Almería
(CASI, Agroponiente, Agroejido, La Unión, Costa de Almería, Vega Cañada, Agrupa2…).

## De dónde salen los datos

De la API pública y gratuita de **Pizarra Almería** (pizarraalmeria.es), que recoge
cada día las pizarras que publica cada entidad. Su aviso legal permite usar la API
citando la entidad que publicó cada cotización. Los precios son orientativos.

## Qué hace cada archivo

- `index.html`: la app que ves en el móvil.
- `actualizar.py`: descarga los precios de los últimos 45 días y los guarda en `data/precios.json`.
- `.github/workflows/actualizar.yml`: le dice a GitHub que ejecute `actualizar.py`
  cada 15 minutos de lunes a sábado en horario de subasta, y una vez por la tarde.

La app intenta leer la API en directo; si el navegador no la deja, usa el archivo
guardado (como mucho, 15 minutos de retraso en horario de subasta).

## Cómo ponerla en marcha desde el móvil

1. En github.com crea un repositorio nuevo llamado `pizarra-almeria`, **público**.
2. Sube `index.html` y `actualizar.py` (Add file → Upload files).
3. Crea el archivo del horario: Add file → Create new file. De nombre escribe
   exactamente `.github/workflows/actualizar.yml` y pega dentro el contenido de
   ese archivo. Guarda (Commit changes).
4. Settings → Pages → en "Branch" elige `main` y la carpeta `/ (root)` → Save.
5. Pestaña Actions → "Actualizar precios" → Run workflow. Espera 1–2 minutos
   a que salga en verde.
6. Abre `https://TU-USUARIO.github.io/pizarra-almeria/` en Chrome y, en el menú ⋮,
   pulsa "Añadir a pantalla de inicio".

## Uso

- **Por producto**: media de todas las pizarras del día, rango mínimo–máximo y
  cambio respecto a la sesión anterior. Toca un producto para ver cada cooperativa
  y la gráfica de las últimas sesiones.
- **Por cooperativa**: la pizarra completa de una cooperativa.
- La ☆ fija tus productos favoritos arriba. El selector de arriba cambia de día.
