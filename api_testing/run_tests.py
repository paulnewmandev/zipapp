#!/usr/bin/env python3
"""
Script para ejecutar tests de API desde línea de comandos.

Uso:
    python run_tests.py                          # Ejecuta demo
    python run_tests.py tests.yaml               # Ejecuta tests desde YAML
    python run_tests.py tests.yaml -o results    # Guarda resultados en results.json
"""

import argparse
import sys
from pathlib import Path

from api_tester import (
    APITester,
    HttpMethod,
    AuthConfig,
    AuthType,
    load_tests_from_yaml
)


def run_demo():
    """Ejecuta una demo con JSONPlaceholder API."""
    print("=" * 60)
    print("API Testing Framework - Demo con JSONPlaceholder")
    print("=" * 60)
    
    tester = APITester(base_url="https://jsonplaceholder.typicode.com")
    
    # Tests de ejemplo
    tests = [
        {
            "endpoint": "/posts",
            "method": HttpMethod.GET,
            "expected_status": 200,
            "name": "Listar todos los posts"
        },
        {
            "endpoint": "/posts/1",
            "method": HttpMethod.GET,
            "expected_status": 200,
            "expected_response": {"id": 1, "userId": 1},
            "name": "Obtener post específico"
        },
        {
            "endpoint": "/posts",
            "method": HttpMethod.POST,
            "body": {"title": "Test", "body": "Contenido", "userId": 1},
            "expected_status": 201,
            "name": "Crear nuevo post"
        },
        {
            "endpoint": "/posts/1",
            "method": HttpMethod.PUT,
            "body": {"id": 1, "title": "Actualizado", "body": "Nuevo contenido", "userId": 1},
            "expected_status": 200,
            "name": "Actualizar post"
        },
        {
            "endpoint": "/posts/1",
            "method": HttpMethod.DELETE,
            "expected_status": 200,
            "name": "Eliminar post"
        },
        {
            "endpoint": "/users/1",
            "method": HttpMethod.GET,
            "expected_status": 200,
            "expected_schema": {
                "type": "object",
                "required": ["id", "name", "email"],
                "properties": {
                    "id": {"type": "integer"},
                    "name": {"type": "string"},
                    "email": {"type": "string"}
                }
            },
            "name": "Validar esquema de usuario"
        },
        {
            "endpoint": "/posts/99999",
            "method": HttpMethod.GET,
            "expected_status": 404,
            "name": "Recurso no existente (404)"
        }
    ]
    
    print("\nEjecutando tests...\n")
    
    for test in tests:
        result = tester.test_endpoint(**test)
        status_icon = "✓" if result.passed else "✗"
        status_color = "\033[92m" if result.passed else "\033[91m"
        reset = "\033[0m"
        print(f"{status_color}{status_icon}{reset} {test['name']}: "
              f"Status {result.status_code}, Tiempo: {result.response_time:.3f}s")
        if not result.passed and result.error_message:
            print(f"    → {result.error_message}")
    
    tester.print_summary()
    return tester


def run_from_yaml(yaml_path: str, output_path: str = None):
    """Ejecuta tests desde un archivo YAML."""
    if not Path(yaml_path).exists():
        print(f"Error: Archivo no encontrado: {yaml_path}")
        sys.exit(1)
    
    print(f"Cargando tests desde: {yaml_path}")
    test_cases = load_tests_from_yaml(yaml_path)
    print(f"Tests encontrados: {len(test_cases)}")
    print("\nEjecutando tests...\n")
    
    tester = APITester()
    tester.run_test_suite(test_cases)
    tester.print_summary()
    
    if output_path:
        output_file = f"{output_path}.json" if not output_path.endswith('.json') else output_path
        tester.export_results_json(output_file)
    
    # Retornar código de salida basado en resultados
    failed = sum(1 for r in tester.results if not r.passed)
    return 0 if failed == 0 else 1


def main():
    parser = argparse.ArgumentParser(
        description="API Testing Framework - Ejecuta tests de API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python run_tests.py                      # Ejecuta demo
  python run_tests.py tests.yaml           # Ejecuta tests desde YAML
  python run_tests.py tests.yaml -o out    # Guarda en out.json
  python run_tests.py -u https://api.com   # Demo con URL personalizada
        """
    )
    
    parser.add_argument(
        "yaml_file",
        nargs="?",
        help="Archivo YAML con definición de tests"
    )
    
    parser.add_argument(
        "-o", "--output",
        help="Archivo de salida para resultados (JSON)"
    )
    
    parser.add_argument(
        "-u", "--url",
        help="URL base para la demo"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Modo verbose"
    )
    
    args = parser.parse_args()
    
    try:
        if args.yaml_file:
            exit_code = run_from_yaml(args.yaml_file, args.output)
            sys.exit(exit_code)
        else:
            tester = run_demo()
            if args.output:
                output_file = f"{args.output}.json" if not args.output.endswith('.json') else args.output
                tester.export_results_json(output_file)
    except KeyboardInterrupt:
        print("\n\nTests cancelados por el usuario.")
        sys.exit(130)
    except Exception as e:
        print(f"\nError: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
