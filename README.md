# GitHub Skill Auditor

Herramienta de CLI para auditar y extraer el "conocimiento real" de un usuario de GitHub analizando sus repositorios públicos.

## Requisitos

- Python 3.10+
- Conexión a Internet

## Instalación

1.  (Opcional pero recomendado) Crea un entorno virtual:
    ```bash
    python -m venv venv
    # Windows
    .\venv\Scripts\activate
    # Linux/Mac
    source venv/bin/activate
    ```

2.  Instala las dependencias:
    ```bash
    pip install -r requirements.txt
    ```

## Uso

Ejecuta el script principal:

```bash
python main.py
```

El programa te pedirá:
1.  **GitHub Username**: El usuario que quieres auditar.
2.  **Personal Access Token** (Opcional): Si tienes muchos repositorios o haces muchas consultas, GitHub puede bloquearte temporalmente (Rate Limit). Un token evita esto.

### Cómo obtener un GitHub Personal Access Token (PAT)

Si necesitas un token para evitar límites de API:
1.  Ve a [GitHub Settings > Developer settings > Personal access tokens > Tokens (classic)](https://github.com/settings/tokens).
2.  Haz clic en **Generate new token (classic)**.
3.  Dale un nombre (ej: "Auditor CLI").
4.  No necesitas marcar nungún "scope" o permiso especial para leer repositorios públicos (`public_repo` solo es necesario si quieres auditar repos privados, pero este script está diseñado para públicos). Simplemente con el token vacío de scopes ya tienes 5000 peticiones/hora para datos públicos.
5.  Haz clic en **Generate token**.
6.  Copia el token (empieza por `ghp_...`) y pégalo cuando el script te lo pida.

## Funcionamiento Técnico

El script utiliza la API de GitHub para listar repositorios y luego hace peticiones ligeras a los archivos "raw" (`requirements.txt`, `package.json`, etc.) para no tener que descargar todo el código fuente.