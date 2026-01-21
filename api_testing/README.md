# API Testing Framework en Python

Framework completo para testing de cualquier API REST.

## Características

- ✅ Soporte para todos los métodos HTTP (GET, POST, PUT, DELETE, PATCH, HEAD, OPTIONS)
- ✅ Validación de esquemas JSON (JSON Schema)
- ✅ Validación de respuestas esperadas
- ✅ Manejo de autenticación (Bearer Token, API Key, Basic Auth)
- ✅ Reintentos automáticos con backoff exponencial
- ✅ Configuración mediante archivos YAML
- ✅ Generación de reportes en JSON
- ✅ Salida con colores en terminal
- ✅ Soporte para headers personalizados
- ✅ Timeout configurable

## Instalación

```bash
# Clonar o navegar al directorio
cd api_testing

# Instalar dependencias
pip install -r requirements.txt
```

## Uso Rápido

### 1. Uso Programático

```python
from api_tester import APITester, HttpMethod, AuthConfig, AuthType

# Crear instancia del tester
tester = APITester(base_url="https://api.example.com")

# Test GET simple
result = tester.test_endpoint(
    "/users",
    method=HttpMethod.GET,
    expected_status=200
)

# Test POST con body
result = tester.test_endpoint(
    "/users",
    method=HttpMethod.POST,
    body={"name": "Juan", "email": "juan@email.com"},
    expected_status=201
)

# Ver resumen
tester.print_summary()
```

### 2. Con Autenticación

```python
# Bearer Token
auth = AuthConfig(
    auth_type=AuthType.BEARER,
    token="tu-token-aqui"
)

tester = APITester(
    base_url="https://api.example.com",
    default_auth=auth
)

# API Key
auth = AuthConfig(
    auth_type=AuthType.API_KEY,
    api_key="tu-api-key",
    api_key_header="X-API-Key"  # Header personalizado
)

# Basic Auth
auth = AuthConfig(
    auth_type=AuthType.BASIC,
    username="usuario",
    password="contraseña"
)
```

### 3. Validación de Esquema JSON

```python
user_schema = {
    "type": "object",
    "required": ["id", "name", "email"],
    "properties": {
        "id": {"type": "integer"},
        "name": {"type": "string"},
        "email": {"type": "string"}
    }
}

result = tester.test_endpoint(
    "/users/1",
    method=HttpMethod.GET,
    expected_status=200,
    expected_schema=user_schema
)
```

### 4. Validación de Respuesta Esperada

```python
result = tester.test_endpoint(
    "/users/1",
    method=HttpMethod.GET,
    expected_response={
        "id": 1,
        "name": "Juan García",
        "active": True
    }
)
```

### 5. Cargar Tests desde YAML

```python
from api_tester import APITester, load_tests_from_yaml

# Cargar tests desde archivo YAML
test_cases = load_tests_from_yaml("tests_example.yaml")

# Ejecutar suite de tests
tester = APITester()
results = tester.run_test_suite(test_cases)

# Ver resumen y exportar
tester.print_summary()
tester.export_results_json("resultados.json")
```

## Archivo YAML de Configuración

Ejemplo de `tests.yaml`:

```yaml
base_url: https://api.example.com

tests:
  - name: "Obtener usuarios"
    endpoint: /users
    method: GET
    expected_status: 200
    
  - name: "Crear usuario"
    endpoint: /users
    method: POST
    body:
      name: "Juan"
      email: "juan@email.com"
    expected_status: 201
    expected_response:
      name: "Juan"
    
  - name: "Actualizar usuario"
    endpoint: /users/1
    method: PUT
    body:
      name: "Juan Actualizado"
    expected_status: 200
    
  - name: "Test con autenticación"
    endpoint: /protected
    method: GET
    auth:
      type: bearer
      token: "mi-token"
    expected_status: 200
```

## Ejecutar Demo

```bash
python api_tester.py
```

Esto ejecutará una demo con la API de JSONPlaceholder.

## Estructura del Proyecto

```
api_testing/
├── api_tester.py       # Módulo principal
├── requirements.txt    # Dependencias
├── tests_example.yaml  # Ejemplo de configuración
└── README.md          # Esta documentación
```

## Exportar Resultados

```python
# Exportar a JSON
tester.export_results_json("resultados.json")
```

El archivo JSON incluye:
- Resumen (total, passed, failed)
- Detalles de cada test
- Tiempos de respuesta
- Errores encontrados
- Assertions realizadas

## Ejemplo de Salida

```
============================================================
RESUMEN DE TESTS
============================================================
+------------------------------------------+--------+--------+---------+----------+
| Test                                     | Método | Status | Tiempo  | Resultado|
+------------------------------------------+--------+--------+---------+----------+
| Get all posts                            | GET    | 200    | 0.234s  | PASSED   |
| Create new post                          | POST   | 201    | 0.156s  | PASSED   |
| Update post                              | PUT    | 200    | 0.189s  | PASSED   |
| Delete post                              | DELETE | 200    | 0.123s  | PASSED   |
+------------------------------------------+--------+--------+---------+----------+

Estadísticas:
  Total: 4
  Passed: 4
  Failed: 0
  Tasa de éxito: 100.0%
  Tiempo promedio: 0.176s
```

## Características Avanzadas

### Reintentos Automáticos

```python
result = tester.test_endpoint(
    "/endpoint",
    retries=3,           # Número de reintentos
    retry_delay=1.0      # Delay base (con backoff exponencial)
)
```

### Headers Personalizados

```python
tester = APITester(
    base_url="https://api.example.com",
    default_headers={
        "Content-Type": "application/json",
        "Accept-Language": "es-ES"
    }
)
```

### Sin Verificación SSL

```python
tester = APITester(
    base_url="https://api.example.com",
    verify_ssl=False  # Para desarrollo/testing
)
```

## Licencia

MIT
