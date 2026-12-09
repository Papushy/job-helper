# Constitución

## Objetivo

Ayuda personal de búsqueda de empleo que recolecta y filtra ofertas de LinkedIn para una persona. La herramienta lista hasta cinco ofertas al día con una puntuación determinista, y cubre también la recolección y el filtrado. La memoria semántica es opcional y se activa con `OLLAMA_BASE_URL`: sus embeddings los calcula Ollama en local; Mem0 se llama sin inferencia y no extrae hechos. No es un servicio multiusuario.

## Alcance

Entra: una persona en su equipo, con Windows o macOS; ofertas de LinkedIn; perfil local; criterios locales; sesión de Chrome dedicada, abierta a mano con un script; escritura en la caja de búsqueda y en la caja de ubicación del filtro de LinkedIn, y clics en los filtros de ubicación y fecha; filtros y puntuación deterministas; shortlist diaria; memoria semántica opcional con Mem0 y Qdrant local, con Ollama local para los embeddings; notificación opcional en Telegram al terminar bien la shortlist, solo si `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` están definidas y no en blanco en el entorno que recibe el listado; documentación local; agentes del repositorio. Por defecto, sin esas variables ni memoria ni Ollama remoto, el tratamiento sigue siendo local en el equipo. Queda fuera: login automatizado, clics en resultados de LinkedIn, escritura en cualquier otro campo de LinkedIn, bot interactivo de Telegram, historial de mensajes de Telegram en disco, decisiones sobre personas, perfilado de personas, servicio remoto ofrecido por este proyecto, datos de menores y cualquier servicio de IA externo obligatorio.

## Principios

- El dominio no hace entrada ni salida.
- Capas claras: dominio, aplicación, infraestructura y shared; composición única en `job_helper.bootstrap`.
- Playwright solo en `infrastructure/browser/`; LangChain/LangGraph solo en `infrastructure/ai/`; PyYAML solo en `infrastructure/storage/`.
- Coste: los embeddings de la memoria se calculan en local con Ollama, sin coste de API. La puntuación no usa modelos.
- Sin servicio externo de IA, salvo lo que decida quien usa la herramienta al apuntar `OLLAMA_BASE_URL` a otro host.
- Privacidad: ficheros reales fuera de git; sin secretos en logs ni errores; puertos locales; en LinkedIn solo se escribe en la caja de búsqueda y en la caja de ubicación del filtro, y solo se hace clic en los filtros; Telegram opt-in con minimización de campos en el mensaje y sin historial en disco; telemetría de Langfuse opcional, local, con retención de 30 días y borrado inmediato con `setup-langfuse reset --drop-data`.
- Honestidad: no afirmar cumplimiento legal; huecos declarados; no inventar datos.
- Riesgo de LinkedIn: escribir en las cajas de LinkedIn y hacer clic en sus filtros puede contar como automatización que sus condiciones de uso no permiten. La aceptación de ese riesgo corresponde a quien usa la herramienta, y nadie la da en su nombre. No hay consulta legal sobre él.

## Datos personales

- **Rol en el tratamiento:** responsable
- **Interesados:** la persona que configura y usa el proyecto y las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que mencionan personas sí se tratan como datos personales de terceros: su carácter profesional y su publicidad no excluyen el tratamiento (consulta legal del autor original, respondida el 2026-12-02). No se tratan datos de menores de 14 años.
- **Base jurídica:** interés legítimo (RGPD 6.1.f) — la búsqueda de empleo de la persona usuaria. El test de tres partes (considerando 47) está documentado en `docs/dpia.md`. Es el análisis del autor original, sin revisión de quien usa este fork.
- **Categorías especiales:** no
- **Encargados:** ninguno para los embeddings de la memoria ni para la redacción de candidatura (`OLLAMA_CHAT_MODEL`) mientras Ollama corre en local, sin transferencia a terceros. Ollama recibe el texto del perfil y, por cada oferta evaluada en la shortlist, su título y su descripción para embeddings; en el CLI de generación, además el CV canónico completo y la descripción refetch de cada oferta seleccionada, sin `hiring_contact`. El ID de LinkedIn, la empresa, la URL y el total de encaje se guardan como metadatos locales en Mem0, con el mismo plazo de conservación. Si quien usa la herramienta apunta `OLLAMA_BASE_URL` a otro host, ese host pasa a ser un encargado que la persona responsable debe evaluar (RGPD 28), también para el chat de redacción. Con Telegram activo, el operador de la API de Telegram recibe por HTTPS un mensaje con el resumen de la shortlist (título, empresa, modalidad, ubicación si existe, puntuación total y URL de cada oferta, o un aviso de lista vacía); no recibe `hiring_contact` ni la descripción completa, y job-helper no guarda copia del mensaje en disco. Ese destinatario lo evalúa quien configura el bot (RGPD 28).
- **Conservación:** con la memoria activada, el texto original del perfil y de cada oferta evaluada, con sus metadatos, lleva `saved_at`, la fecha de guardado en UTC, y se conserva en Qdrant y en el historial local de Mem0, dentro de `data/`. El código aplica un bloqueo de las ofertas a los 30 días y su supresión, con el borrado manual según el README, 5 años después del bloqueo (RGPD 5.1.e; LOPDGDD 32.1). Los dos plazos están pendientes de decisión de quien usa la herramienta. El perfil se reemplaza en cada ejecución. Sin memoria, ese texto no se guarda.
- **Estado de la DPIA:** el análisis de `docs/dpia.md` es del autor original (hecho el 2026-12-02 y revisado el 2026-12-03, con una revalidación del 2026-12-04 sin revisar). El documento incluye una actualización descriptiva del 2026-12-09 por la notificación opcional en Telegram; no revalida el análisis. Quien usa este fork no lo ha revisado, ni la base jurídica, las consultas legales, las revisiones de riesgo o la aceptación del riesgo residual.
