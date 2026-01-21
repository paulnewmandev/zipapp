#!/usr/bin/env python3
"""
API Testing Framework
=====================
Un framework completo para testing de cualquier API REST.

Características:
- Soporte para todos los métodos HTTP (GET, POST, PUT, DELETE, PATCH)
- Validación de esquemas JSON
- Manejo de autenticación (Bearer, API Key, Basic Auth)
- Reintentos automáticos con backoff exponencial
- Generación de reportes
- Configuración mediante YAML
- Ejecución de suites de tests
"""

import json
import time
import logging
import sys
from datetime import datetime
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from enum import Enum
import requests
from requests.auth import HTTPBasicAuth
from colorama import init, Fore, Style
from tabulate import tabulate

# Inicializar colorama para colores en terminal
init(autoreset=True)

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class HttpMethod(Enum):
    """Métodos HTTP soportados."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"


class AuthType(Enum):
    """Tipos de autenticación soportados."""
    NONE = "none"
    BEARER = "bearer"
    API_KEY = "api_key"
    BASIC = "basic"


@dataclass
class AuthConfig:
    """Configuración de autenticación."""
    auth_type: AuthType = AuthType.NONE
    token: Optional[str] = None
    api_key: Optional[str] = None
    api_key_header: str = "X-API-Key"
    username: Optional[str] = None
    password: Optional[str] = None


@dataclass
class TestCase:
    """Representa un caso de prueba individual."""
    name: str
    url: str
    method: HttpMethod = HttpMethod.GET
    headers: Dict[str, str] = field(default_factory=dict)
    params: Dict[str, Any] = field(default_factory=dict)
    body: Optional[Dict[str, Any]] = None
    expected_status: int = 200
    expected_schema: Optional[Dict[str, Any]] = None
    expected_response: Optional[Dict[str, Any]] = None
    timeout: float = 30.0
    retries: int = 3
    retry_delay: float = 1.0
    auth: Optional[AuthConfig] = None
    description: str = ""
    tags: List[str] = field(default_factory=list)


@dataclass
class TestResult:
    """Resultado de un caso de prueba."""
    test_case: TestCase
    passed: bool
    status_code: Optional[int] = None
    response_time: float = 0.0
    response_body: Optional[Any] = None
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    assertions: List[Dict[str, Any]] = field(default_factory=list)


class APITester:
    """
    Clase principal para testing de APIs.
    
    Ejemplo de uso:
    ```python
    tester = APITester(base_url="https://api.example.com")
    
    # Test simple GET
    result = tester.test_endpoint("/users", method=HttpMethod.GET)
    
    # Test POST con body
    result = tester.test_endpoint(
        "/users",
        method=HttpMethod.POST,
        body={"name": "John", "email": "john@example.com"},
        expected_status=201
    )
    ```
    """
    
    def __init__(
        self,
        base_url: str = "",
        default_headers: Optional[Dict[str, str]] = None,
        default_auth: Optional[AuthConfig] = None,
        default_timeout: float = 30.0,
        verify_ssl: bool = True
    ):
        """
        Inicializa el tester de API.
        
        Args:
            base_url: URL base para todas las peticiones
            default_headers: Headers por defecto para todas las peticiones
            default_auth: Configuración de autenticación por defecto
            default_timeout: Timeout por defecto en segundos
            verify_ssl: Si verificar certificados SSL
        """
        self.base_url = base_url.rstrip('/')
        self.default_headers = default_headers or {"Content-Type": "application/json"}
        self.default_auth = default_auth
        self.default_timeout = default_timeout
        self.verify_ssl = verify_ssl
        self.session = requests.Session()
        self.results: List[TestResult] = []
    
    def _build_url(self, endpoint: str) -> str:
        """Construye la URL completa."""
        if endpoint.startswith(('http://', 'https://')):
            return endpoint
        return f"{self.base_url}/{endpoint.lstrip('/')}"
    
    def _get_auth(self, auth: Optional[AuthConfig]) -> Optional[Union[HTTPBasicAuth, None]]:
        """Configura la autenticación según el tipo."""
        auth = auth or self.default_auth
        if not auth or auth.auth_type == AuthType.NONE:
            return None
        if auth.auth_type == AuthType.BASIC:
            return HTTPBasicAuth(auth.username or "", auth.password or "")
        return None
    
    def _get_headers(
        self,
        custom_headers: Optional[Dict[str, str]],
        auth: Optional[AuthConfig]
    ) -> Dict[str, str]:
        """Construye los headers para la petición."""
        headers = {**self.default_headers}
        
        # Agregar autenticación a headers si es necesario
        auth = auth or self.default_auth
        if auth:
            if auth.auth_type == AuthType.BEARER and auth.token:
                headers["Authorization"] = f"Bearer {auth.token}"
            elif auth.auth_type == AuthType.API_KEY and auth.api_key:
                headers[auth.api_key_header] = auth.api_key
        
        # Agregar headers personalizados
        if custom_headers:
            headers.update(custom_headers)
        
        return headers
    
    def _make_request(
        self,
        url: str,
        method: HttpMethod,
        headers: Dict[str, str],
        params: Dict[str, Any],
        body: Optional[Dict[str, Any]],
        timeout: float,
        auth: Optional[AuthConfig]
    ) -> requests.Response:
        """Realiza la petición HTTP."""
        request_kwargs = {
            "url": url,
            "headers": headers,
            "params": params,
            "timeout": timeout,
            "verify": self.verify_ssl,
            "auth": self._get_auth(auth)
        }
        
        if body is not None and method in [HttpMethod.POST, HttpMethod.PUT, HttpMethod.PATCH]:
            request_kwargs["json"] = body
        
        return self.session.request(method.value, **request_kwargs)
    
    def _validate_schema(self, data: Any, schema: Dict[str, Any]) -> tuple[bool, str]:
        """Valida la respuesta contra un esquema JSON."""
        try:
            from jsonschema import validate, ValidationError
            validate(instance=data, schema=schema)
            return True, ""
        except ValidationError as e:
            return False, str(e.message)
        except Exception as e:
            return False, f"Error validando esquema: {str(e)}"
    
    def _validate_response(
        self,
        actual: Any,
        expected: Dict[str, Any],
        path: str = ""
    ) -> List[Dict[str, Any]]:
        """Valida que la respuesta contenga los valores esperados."""
        assertions = []
        
        if isinstance(expected, dict):
            for key, value in expected.items():
                current_path = f"{path}.{key}" if path else key
                if isinstance(actual, dict):
                    if key not in actual:
                        assertions.append({
                            "path": current_path,
                            "expected": value,
                            "actual": "KEY_NOT_FOUND",
                            "passed": False
                        })
                    else:
                        assertions.extend(
                            self._validate_response(actual[key], value, current_path)
                        )
                else:
                    assertions.append({
                        "path": current_path,
                        "expected": value,
                        "actual": actual,
                        "passed": False
                    })
        else:
            assertions.append({
                "path": path,
                "expected": expected,
                "actual": actual,
                "passed": actual == expected
            })
        
        return assertions
    
    def test_endpoint(
        self,
        endpoint: str,
        method: HttpMethod = HttpMethod.GET,
        headers: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, Any]] = None,
        body: Optional[Dict[str, Any]] = None,
        expected_status: int = 200,
        expected_schema: Optional[Dict[str, Any]] = None,
        expected_response: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
        retries: int = 3,
        retry_delay: float = 1.0,
        auth: Optional[AuthConfig] = None,
        name: str = "",
        description: str = ""
    ) -> TestResult:
        """
        Ejecuta un test contra un endpoint.
        
        Args:
            endpoint: Ruta del endpoint (o URL completa)
            method: Método HTTP
            headers: Headers personalizados
            params: Parámetros de query string
            body: Cuerpo de la petición (para POST, PUT, PATCH)
            expected_status: Código de estado esperado
            expected_schema: Esquema JSON para validar la respuesta
            expected_response: Valores esperados en la respuesta
            timeout: Timeout en segundos
            retries: Número de reintentos
            retry_delay: Delay base entre reintentos (con backoff exponencial)
            auth: Configuración de autenticación
            name: Nombre del test
            description: Descripción del test
        
        Returns:
            TestResult con los resultados del test
        """
        url = self._build_url(endpoint)
        final_headers = self._get_headers(headers, auth)
        final_timeout = timeout or self.default_timeout
        params = params or {}
        
        test_case = TestCase(
            name=name or f"{method.value} {endpoint}",
            url=url,
            method=method,
            headers=final_headers,
            params=params,
            body=body,
            expected_status=expected_status,
            expected_schema=expected_schema,
            expected_response=expected_response,
            timeout=final_timeout,
            retries=retries,
            retry_delay=retry_delay,
            auth=auth,
            description=description
        )
        
        result = self._execute_test(test_case)
        self.results.append(result)
        return result
    
    def _execute_test(self, test_case: TestCase) -> TestResult:
        """Ejecuta un caso de prueba individual."""
        start_time = time.time()
        last_error = None
        response = None
        
        # Intentar con reintentos
        for attempt in range(test_case.retries):
            try:
                response = self._make_request(
                    url=test_case.url,
                    method=test_case.method,
                    headers=test_case.headers,
                    params=test_case.params,
                    body=test_case.body,
                    timeout=test_case.timeout,
                    auth=test_case.auth
                )
                break  # Éxito, salir del loop
            except requests.exceptions.RequestException as e:
                last_error = str(e)
                if attempt < test_case.retries - 1:
                    # Backoff exponencial
                    delay = test_case.retry_delay * (2 ** attempt)
                    logger.warning(
                        f"Intento {attempt + 1} fallido para {test_case.name}. "
                        f"Reintentando en {delay}s..."
                    )
                    time.sleep(delay)
        
        response_time = time.time() - start_time
        
        # Si no hubo respuesta después de todos los intentos
        if response is None:
            return TestResult(
                test_case=test_case,
                passed=False,
                response_time=response_time,
                error_message=f"Request failed after {test_case.retries} attempts: {last_error}"
            )
        
        # Procesar respuesta
        try:
            response_body = response.json()
        except json.JSONDecodeError:
            response_body = response.text
        
        # Validaciones
        assertions = []
        passed = True
        error_messages = []
        
        # Validar status code
        status_passed = response.status_code == test_case.expected_status
        assertions.append({
            "type": "status_code",
            "expected": test_case.expected_status,
            "actual": response.status_code,
            "passed": status_passed
        })
        if not status_passed:
            passed = False
            error_messages.append(
                f"Status code: esperado {test_case.expected_status}, "
                f"recibido {response.status_code}"
            )
        
        # Validar esquema JSON si se proporciona
        if test_case.expected_schema and isinstance(response_body, (dict, list)):
            schema_valid, schema_error = self._validate_schema(
                response_body,
                test_case.expected_schema
            )
            assertions.append({
                "type": "schema",
                "passed": schema_valid,
                "error": schema_error
            })
            if not schema_valid:
                passed = False
                error_messages.append(f"Schema validation failed: {schema_error}")
        
        # Validar valores esperados en respuesta
        if test_case.expected_response and isinstance(response_body, dict):
            response_assertions = self._validate_response(
                response_body,
                test_case.expected_response
            )
            assertions.extend(response_assertions)
            for assertion in response_assertions:
                if not assertion.get("passed", True):
                    passed = False
                    error_messages.append(
                        f"Response validation failed at '{assertion['path']}': "
                        f"esperado {assertion['expected']}, recibido {assertion['actual']}"
                    )
        
        return TestResult(
            test_case=test_case,
            passed=passed,
            status_code=response.status_code,
            response_time=response_time,
            response_body=response_body,
            error_message="; ".join(error_messages) if error_messages else None,
            assertions=assertions
        )
    
    def run_test_suite(self, test_cases: List[TestCase]) -> List[TestResult]:
        """Ejecuta una suite de casos de prueba."""
        results = []
        for test_case in test_cases:
            logger.info(f"Ejecutando: {test_case.name}")
            result = self._execute_test(test_case)
            results.append(result)
            self.results.append(result)
            
            # Mostrar resultado inmediato
            if result.passed:
                print(f"{Fore.GREEN}✓ {test_case.name} - PASSED ({result.response_time:.3f}s){Style.RESET_ALL}")
            else:
                print(f"{Fore.RED}✗ {test_case.name} - FAILED ({result.response_time:.3f}s){Style.RESET_ALL}")
                if result.error_message:
                    print(f"  {Fore.YELLOW}→ {result.error_message}{Style.RESET_ALL}")
        
        return results
    
    def print_summary(self) -> None:
        """Imprime un resumen de todos los tests ejecutados."""
        if not self.results:
            print("No hay resultados de tests.")
            return
        
        total = len(self.results)
        passed = sum(1 for r in self.results if r.passed)
        failed = total - passed
        
        print("\n" + "=" * 60)
        print(f"{Fore.CYAN}RESUMEN DE TESTS{Style.RESET_ALL}")
        print("=" * 60)
        
        # Tabla de resultados
        table_data = []
        for result in self.results:
            status = f"{Fore.GREEN}PASSED{Style.RESET_ALL}" if result.passed else f"{Fore.RED}FAILED{Style.RESET_ALL}"
            table_data.append([
                result.test_case.name[:40],
                result.test_case.method.value,
                result.status_code or "N/A",
                f"{result.response_time:.3f}s",
                status
            ])
        
        print(tabulate(
            table_data,
            headers=["Test", "Método", "Status", "Tiempo", "Resultado"],
            tablefmt="grid"
        ))
        
        # Estadísticas
        print(f"\n{Fore.CYAN}Estadísticas:{Style.RESET_ALL}")
        print(f"  Total: {total}")
        print(f"  {Fore.GREEN}Passed: {passed}{Style.RESET_ALL}")
        print(f"  {Fore.RED}Failed: {failed}{Style.RESET_ALL}")
        print(f"  Tasa de éxito: {(passed/total)*100:.1f}%")
        
        avg_time = sum(r.response_time for r in self.results) / total
        print(f"  Tiempo promedio: {avg_time:.3f}s")
    
    def export_results_json(self, filepath: str) -> None:
        """Exporta los resultados a un archivo JSON."""
        export_data = {
            "summary": {
                "total": len(self.results),
                "passed": sum(1 for r in self.results if r.passed),
                "failed": sum(1 for r in self.results if not r.passed),
                "timestamp": datetime.now().isoformat()
            },
            "results": [
                {
                    "name": r.test_case.name,
                    "url": r.test_case.url,
                    "method": r.test_case.method.value,
                    "passed": r.passed,
                    "status_code": r.status_code,
                    "response_time": r.response_time,
                    "error_message": r.error_message,
                    "assertions": r.assertions,
                    "timestamp": r.timestamp.isoformat()
                }
                for r in self.results
            ]
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        print(f"Resultados exportados a: {filepath}")
    
    def clear_results(self) -> None:
        """Limpia los resultados almacenados."""
        self.results.clear()


def load_tests_from_yaml(filepath: str) -> List[TestCase]:
    """
    Carga casos de prueba desde un archivo YAML.
    
    Ejemplo de archivo YAML:
    ```yaml
    base_url: https://api.example.com
    tests:
      - name: Get all users
        endpoint: /users
        method: GET
        expected_status: 200
      
      - name: Create user
        endpoint: /users
        method: POST
        body:
          name: John
          email: john@example.com
        expected_status: 201
    ```
    """
    import yaml
    
    with open(filepath, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    base_url = config.get('base_url', '')
    test_cases = []
    
    for test in config.get('tests', []):
        method = HttpMethod[test.get('method', 'GET').upper()]
        
        # Configurar autenticación si existe
        auth = None
        if 'auth' in test:
            auth_config = test['auth']
            auth = AuthConfig(
                auth_type=AuthType[auth_config.get('type', 'none').upper()],
                token=auth_config.get('token'),
                api_key=auth_config.get('api_key'),
                api_key_header=auth_config.get('api_key_header', 'X-API-Key'),
                username=auth_config.get('username'),
                password=auth_config.get('password')
            )
        
        endpoint = test.get('endpoint', test.get('url', ''))
        if base_url and not endpoint.startswith(('http://', 'https://')):
            url = f"{base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        else:
            url = endpoint
        
        test_cases.append(TestCase(
            name=test.get('name', f"{method.value} {endpoint}"),
            url=url,
            method=method,
            headers=test.get('headers', {}),
            params=test.get('params', {}),
            body=test.get('body'),
            expected_status=test.get('expected_status', 200),
            expected_schema=test.get('expected_schema'),
            expected_response=test.get('expected_response'),
            timeout=test.get('timeout', 30.0),
            retries=test.get('retries', 3),
            retry_delay=test.get('retry_delay', 1.0),
            auth=auth,
            description=test.get('description', ''),
            tags=test.get('tags', [])
        ))
    
    return test_cases


# Ejemplo de uso
if __name__ == "__main__":
    print(f"{Fore.CYAN}=" * 60)
    print("API Testing Framework - Demo")
    print("=" * 60 + Style.RESET_ALL)
    
    # Crear instancia del tester
    tester = APITester(base_url="https://jsonplaceholder.typicode.com")
    
    # Ejemplo 1: Test GET simple
    print(f"\n{Fore.YELLOW}Ejemplo 1: GET todos los posts{Style.RESET_ALL}")
    result = tester.test_endpoint(
        "/posts",
        method=HttpMethod.GET,
        expected_status=200,
        name="Get all posts"
    )
    print(f"  Status: {result.status_code}, Tiempo: {result.response_time:.3f}s")
    
    # Ejemplo 2: Test GET con parámetros
    print(f"\n{Fore.YELLOW}Ejemplo 2: GET post específico{Style.RESET_ALL}")
    result = tester.test_endpoint(
        "/posts/1",
        method=HttpMethod.GET,
        expected_status=200,
        expected_response={"userId": 1, "id": 1},
        name="Get specific post"
    )
    print(f"  Status: {result.status_code}, Passed: {result.passed}")
    
    # Ejemplo 3: Test POST
    print(f"\n{Fore.YELLOW}Ejemplo 3: POST crear nuevo post{Style.RESET_ALL}")
    result = tester.test_endpoint(
        "/posts",
        method=HttpMethod.POST,
        body={
            "title": "Test Post",
            "body": "Este es un post de prueba",
            "userId": 1
        },
        expected_status=201,
        name="Create new post"
    )
    print(f"  Status: {result.status_code}, Passed: {result.passed}")
    
    # Ejemplo 4: Test PUT
    print(f"\n{Fore.YELLOW}Ejemplo 4: PUT actualizar post{Style.RESET_ALL}")
    result = tester.test_endpoint(
        "/posts/1",
        method=HttpMethod.PUT,
        body={
            "id": 1,
            "title": "Updated Title",
            "body": "Updated body",
            "userId": 1
        },
        expected_status=200,
        name="Update post"
    )
    print(f"  Status: {result.status_code}, Passed: {result.passed}")
    
    # Ejemplo 5: Test DELETE
    print(f"\n{Fore.YELLOW}Ejemplo 5: DELETE eliminar post{Style.RESET_ALL}")
    result = tester.test_endpoint(
        "/posts/1",
        method=HttpMethod.DELETE,
        expected_status=200,
        name="Delete post"
    )
    print(f"  Status: {result.status_code}, Passed: {result.passed}")
    
    # Ejemplo 6: Test con validación de esquema
    print(f"\n{Fore.YELLOW}Ejemplo 6: GET con validación de esquema JSON{Style.RESET_ALL}")
    user_schema = {
        "type": "object",
        "required": ["id", "name", "email"],
        "properties": {
            "id": {"type": "integer"},
            "name": {"type": "string"},
            "email": {"type": "string", "format": "email"}
        }
    }
    result = tester.test_endpoint(
        "/users/1",
        method=HttpMethod.GET,
        expected_status=200,
        expected_schema=user_schema,
        name="Get user with schema validation"
    )
    print(f"  Status: {result.status_code}, Passed: {result.passed}")
    
    # Imprimir resumen
    tester.print_summary()
    
    # Exportar resultados
    tester.export_results_json("test_results.json")
