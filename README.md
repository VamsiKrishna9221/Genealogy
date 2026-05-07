# Caliber Genealogy

Caliber Genealogy is a pharmaceutical manufacturing traceability application for exploring batch genealogy across finished goods, semi-finished goods, raw materials, packing materials, vendors, process parameters, quality attributes, and test results.

The project combines a FastAPI backend with an Angular frontend so manufacturing, quality, and supply-chain users can:

- Search products and batches by plant.
- Trace a batch upstream to its source materials and downstream to impacted products.
- View interactive genealogy trees, radial views, and batch detail pages.
- Review batch quality summaries, CPP/CQA data, QAMS issue counts, and trend analytics.
- Inspect vendor-supplied materials and product-level dashboard metrics.

## Architecture

```text
Caliber-Genealogy/
  backend/               FastAPI application and data access layer
    app/
      main.py            API entry point
      routers/api.py     HTTP endpoints under /api
      data/loader.py     DuckDB-based data loader for Parquet and Excel data
      models/schemas.py  Pydantic response/request models
      config.py          Plant and material-type configuration
    Data/                Local Parquet/Excel data files
    config_*.yaml        Per-plant file and schema configuration
    requirements.txt     Python dependencies
    test_load.py         Concurrent API load test helper

  frontend-angular/      Angular 17 application
    src/app/pages/       Dashboard, tree, batch detail, and trends pages
    src/app/core/        API service and shared models
    package.json         Frontend dependencies and scripts
    nginx.conf           Nginx config for container serving

  docker-compose.yml     Backend and frontend container orchestration
  start.ps1              Windows helper to start backend and frontend dev servers
```

## Technology Stack

- Backend: Python 3.11, FastAPI, Uvicorn, Pydantic, DuckDB, Pandas, PyArrow, OpenPyXL
- Frontend: Angular 17, PrimeNG, PrimeFlex, RxJS, TypeScript
- Data: Parquet files for batch, parent-child, product, QAMS, and test data; Excel for CPP/CQA/trend data
- Deployment: Docker, Docker Compose, Nginx

## Getting Started

### Prerequisites

Install the following before running the project locally:

- Python 3.11 or newer
- Node.js 18 or newer
- npm
- Docker Desktop, optional for containerized runs
- PowerShell, optional for `start.ps1`

### Data and Plant Configuration

The backend reads plant-specific file paths from `backend/config_<plant_sk>.yaml`.

The API defaults to `plant_sk=3`, which maps to `backend/config_3.yaml` and the bundled `backend/Data` files:

- `Batch_Detail.parquet`
- `Parent_Child.parquet`
- `test_result.parquet`
- `PRODUCT.parquet`
- `QAMS.parquet`
- `A&L-DT.xlsx`

Other plant configs, such as `config_1.yaml`, `config_2.yaml`, `config_10.yaml`, `config_13.yaml`, and `config_18.yaml`, must contain valid file names before requests for those `plant_sk` values can load data.

Example:

```yaml
data:
  data_dir: "Data"
  batch_detail: "Batch_Detail.parquet"
  parent_child: "Parent_Child.parquet"
  test_result: "test_result.parquet"
  al_dt: "A&L-DT.xlsx"
  product_list: "PRODUCT.parquet"
```

## Run Locally

### 1. Start the Backend

```powershell
cd Caliber-Genealogy\backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 3002 --reload
```

Backend URLs:

- API root: `http://localhost:3002/`
- Swagger docs: `http://localhost:3002/docs`
- OpenAPI schema: `http://localhost:3002/openapi.json`

### 2. Start the Frontend

In a new terminal:

```powershell
cd Caliber-Genealogy\frontend-angular
npm install
npm start
```

The `npm start` script runs Angular on `http://localhost:3001`.

The checked-in frontend environment currently points to a configured network API URL. For local-only development, update `frontend-angular/src/environments/environment.ts`:

```ts
export const environment = {
  production: false,
  apiBase: 'http://localhost:3002/api'
};
```

### 3. Optional Windows Launcher

You can also start both dev servers from the project root:

```powershell
.\start.ps1
```

This launches:

- Backend on `http://localhost:3002`
- Frontend dev server on `http://localhost:4200`

## Docker

The repository includes Dockerfiles for both applications and a `docker-compose.yml` file.

```powershell
cd Caliber-Genealogy
docker compose up --build
```

Expected service layout:

- Frontend served on `http://localhost`
- Backend listens internally on port `3002`
- `backend/Data` is mounted into the backend container

For a two-container Docker Compose deployment, make sure the frontend's Nginx proxy points to the backend service name:

```nginx
proxy_pass http://backend:3002/api/;
```

Also ensure any Angular `apiBase` used in production is reachable from the browser or uses the same-origin `/api` route.

## API Reference

Interactive API documentation is available at:

```text
http://localhost:3002/docs
```

Important endpoints:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/plants` | List configured plants and material counts |
| `GET` | `/api/products?plant_sk=3` | List product codes |
| `GET` | `/api/product-names?plant_sk=3` | Map product codes to product names |
| `GET` | `/api/product-types?plant_sk=3` | Map product codes to material types |
| `GET` | `/api/product-types-by-date` | Filter product types by manufacturing date |
| `GET` | `/api/manufacturers` | List vendors/manufacturers |
| `GET` | `/api/vendor-batches?vendor_name=<name>` | List supplied RM/PM materials by vendor |
| `GET` | `/api/batches?product_code=<code>` | List batches for a product |
| `GET` | `/api/genealogy?batch_no=<batch>` | Single-level upstream and downstream graph |
| `GET` | `/api/genealogy/full-tree?batch_no=<batch>` | Full upstream graph |
| `GET` | `/api/genealogy/downstream-tree?batch_no=<batch>` | Full downstream graph |
| `GET` | `/api/genealogy/radial?batch_no=<batch>` | Radial genealogy graph |
| `POST` | `/api/expand-node` | Expand a genealogy node |
| `POST` | `/api/trace-backward` | Return upstream batch and edge IDs |
| `POST` | `/api/trace-forward` | Return downstream batch and edge IDs |
| `GET` | `/api/dashboard/<product_code>` | Product dashboard with pagination and quality metrics |
| `GET` | `/api/analytics/<batch_no>` | Batch-level analytics |
| `GET` | `/api/test-results/<batch_no>` | Test result summary for a batch |
| `GET` | `/api/genealogy-analytics/<batch_no>` | Aggregated genealogy quality and supply-chain analytics |
| `GET` | `/api/batch-cpp/<batch_no>` | Critical Process Parameters from Excel |
| `GET` | `/api/batch-cqa/<batch_no>` | Critical Quality Attributes from Excel |
| `GET` | `/api/batch-trends` | Trend data across CPP, CQA, and CMA sheets |

## Build and Test

### Backend Checks

Start the backend, then verify the root endpoint:

```powershell
Invoke-RestMethod http://localhost:3002/
```

Check available products:

```powershell
Invoke-RestMethod "http://localhost:3002/api/products?plant_sk=3"
```

Check the date range in the default batch data:

```powershell
cd Caliber-Genealogy\backend
python check_dates.py
```

Run the concurrent API load test:

```powershell
cd Caliber-Genealogy\backend
pip install requests
python test_load.py 50
```

The project currently includes load-test utilities but no formal `pytest` suite.

### Frontend Build

```powershell
cd Caliber-Genealogy\frontend-angular
npm install
npm run build
```

### Docker Build

```powershell
cd Caliber-Genealogy
docker compose build
```

## Troubleshooting

### Backend Cannot Find Data Files

If the backend raises `FileNotFoundError`, confirm the requested `plant_sk` has a matching `backend/config_<plant_sk>.yaml` and that all configured files exist under the configured `data_dir`.

### Frontend Cannot Reach the API

Check `frontend-angular/src/environments/environment.ts` for local development and `environment.prod.ts` for production builds. The value should point to a reachable FastAPI base URL, usually:

```ts
apiBase: 'http://localhost:3002/api'
```

For same-origin Nginx deployments, use an `/api` route and proxy it to the backend.

### Port Already in Use

Default ports:

- Backend: `3002`
- Frontend via `npm start`: `3001`
- Frontend via `start.ps1`: `4200`
- Docker/Nginx frontend: `80`

Change the relevant command or config if one of these ports is already occupied.

## Releases

Current checked-in application versions:

- Backend API version: `0.3.0`
- Frontend package version: `0.1.0`

No separate release artifacts are included in this repository. Build the frontend and backend from source or with Docker.

## Contributing

1. Create a branch for your change.
2. Keep backend changes focused under `backend/app` and frontend changes under `frontend-angular/src`.
3. Update plant configs when adding or changing data sources.
4. Avoid committing sensitive production data, credentials, or environment-specific IP addresses.
5. Run the relevant backend checks, frontend build, and Docker build before opening a pull request.
6. Document new endpoints, data files, or startup requirements in this README.

## License

No license file is currently included. Add one before distributing or open-sourcing the project.
