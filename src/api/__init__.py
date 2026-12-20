"""FastAPI application (Phase 4).

The application object lives in ``src.api.main``. This package does not import
it here: Vercel loads ``src/api/main.py`` directly under the module name
``src.api.main``. While that file is still initializing, importing
``src.api.schemas`` loads this package. Importing ``src.api.main`` from here at
that moment raises ``ImportError: cannot import name 'app'`` and the function
fails with ``FUNCTION_INVOCATION_FAILED``.
"""
