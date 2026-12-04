# Pizarra Almería (app personal)

App para ver cada día los precios de las subastas de las alhóndigas de Almería
(CASI, Agroponiente, Agroejido, La Unión, Costa de Almería, Vega Cañada, Agrupa2…).

## De dónde salen los datos

- **Pizarra Almería** (pizarraalmeria.es): API pública con las pizarras diarias de CASI,
  Agroponiente, La Unión, Costa de Almería, Vega Cañada, Agroejido, Agrupa2, Unica y Agro San Isidro.
  Su aviso legal permite usar la API citando la entidad de cada cotización.
- **Agrodigital** (agrodigital.es): todos los cortes de la subasta de 13 pizarras, entre ellas
  Agroponiente Adra, El Golfo y Poniente. Solo guarda 7 días; el histórico de cortes se va
  acumulando en `data/`. Su aviso legal pide autorización para reproducir sus contenidos:
  esta app es de uso personal.
- **Web de Agroejido**: los cortes de la subasta de sus centros.

- **Murcia (pestaña Murcia)**: resumen semanal oficial de precios de la Región de Murcia
  (Consejería de Agua, Agricultura, Ganadería y Pesca, esam.carm.es). Precio mínimo y máximo
  de cada producto para toda la región, una vez por semana; `murcia.py` lo lee de sus PDF
  (`.github/workflows/murcia.yml`, una vez al día) y lo guarda en `data/murcia.json`.

**Precio que muestra la app:** la media de los cortes 3º, 4º y 5º de cada pizarra. Si una
pizarra no publica cortes, se usa su media publicada y se marca con *. En Ajustes se eligen
las cooperativas (por defecto, los cuatro centros de Agroponiente).

Cada producto se separa por variedad (Daniela, pera, rama, lamuyo, italiano…), categoría
(1ª, 2ª, destrío) y calibre (G, GG, M, MM…). Precios orientativos en €/kg.

## Archivos

- `index.html`: la app.
- `actualizar.py`: descarga y ordena los precios. GitHub lo ejecuta cada 15 minutos de
  lunes a sábado en horario de subasta (`.github/workflows/actualizar.yml`).
- `data/ultimos.json`: últimos 45 días. `data/resumen.json`: última sesión (avisos y widget).
  `data/historico/`: todo el histórico por meses.
- `android/`: la app Android. GitHub compila la APK sola en cada cambio
  (`.github/workflows/apk.yml`) y la deja en la rama `apk`.

## Funciones

Productos con variedades, categorías y calibres · cortes de la subasta · Mis productos ·
ranking de quién paga mejor · gráficas de 1 semana a toda la campaña · comparar con una
cooperativa, otra categoría u otro producto · calculadora de kilos · avisos de precio y de
pizarra nueva · widget de pantalla de inicio · funciona sin conexión con los últimos precios.
