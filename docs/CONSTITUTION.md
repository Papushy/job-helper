# Constitución

## Objetivo

Ayuda personal de búsqueda de empleo que recolecta y filtra ofertas de LinkedIn para una persona. La herramienta lista hasta cinco ofertas al día con una puntuación determinista, y cubre también la recolección y el filtrado. La memoria semántica es opcional y se activa con `OPENCODE_API_KEY`: sus embeddings usan la API de OpenCode; Mem0 se llama sin inferencia y no extrae hechos. No es un servicio multiusuario.

## Alcance

Entra: una persona en su equipo, con Windows o macOS; ofertas de LinkedIn; perfil local; criterios locales; sesión de Chrome dedicada, abierta a mano con un script; escritura en la caja de búsqueda y en la caja de ubicación del filtro de LinkedIn, y clics en los filtros de ubicación y fecha; filtros y puntuación deterministas; shortlist diaria; memoria semántica opcional con Mem0 y Qdrant local, con la API de OpenCode para los embeddings, declarada en «Datos personales»; documentación local; agentes del repositorio. Queda fuera: login automatizado, clics en resultados de LinkedIn, escritura en cualquier otro campo de LinkedIn, decisiones sobre personas, perfilado de personas, servicio remoto, datos de menores y cualquier servicio de IA distinto de la API de OpenCode.

## Principios

- El dominio no hace entrada ni salida.
- Capas claras: dominio, aplicación, infraestructura y shared; composición única en `job_helper.bootstrap`.
- Playwright solo en `infrastructure/browser/`; LangChain/LangGraph solo en `infrastructure/ai/`; PyYAML solo en `infrastructure/storage/`.
- Coste: con la memoria activada, la API de OpenCode cobra por uso en los embeddings. Sin clave no hay coste de API. La puntuación no usa modelos.
- Sin servicio externo de IA distinto de la API de OpenCode, que solo se usa con `OPENCODE_API_KEY`, salvo lo que decida quien usa la herramienta.
- Privacidad: ficheros reales fuera de git; sin secretos en logs ni errores; puertos locales; en LinkedIn solo se escribe en la caja de búsqueda y en la caja de ubicación del filtro, y solo se hace clic en los filtros; telemetría de Langfuse opcional, local, con retención de 30 días y borrado inmediato con `setup-langfuse reset --drop-data`.
- Honestidad: no afirmar cumplimiento legal; huecos declarados; no inventar datos.
- Riesgo de LinkedIn: escribir en las cajas de LinkedIn y hacer clic en sus filtros puede contar como automatización que sus condiciones de uso no permiten. La aceptación de ese riesgo corresponde a quien usa la herramienta, y nadie la da en su nombre. No hay consulta legal sobre él.

## Datos personales

- **Rol en el tratamiento:** responsable
- **Interesados:** la persona que configura y usa el proyecto y las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que mencionan personas sí se tratan como datos personales de terceros: su carácter profesional y su publicidad no excluyen el tratamiento (consulta legal del autor original, respondida el 2026-12-02). No se tratan datos de menores de 14 años.
- **Base jurídica:** interés legítimo (RGPD 6.1.f) — la búsqueda de empleo de la persona usuaria. El test de tres partes (considerando 47) está documentado en `docs/dpia.md`. Es el análisis del autor original, sin revisión de quien usa este fork.
- **Categorías especiales:** no
- **Encargados:** la API de OpenCode, como encargada del tratamiento (RGPD 28), para los embeddings de la memoria. Recibe datos solo cuando hay `OPENCODE_API_KEY`. El chat no recibe el texto al guardar. Recibe el texto del perfil y, por cada oferta evaluada, su título y su descripción. El ID de LinkedIn, la empresa, la URL y el total de encaje se guardan como metadatos locales en Mem0, con el mismo plazo de conservación. Nunca recibe `hiring_contact`, y ese contacto no se persiste. Sus subencargados son OpenAI para los embeddings y los que la API declare. El contrato de encargo y las garantías de transferencia (RGPD 28.3, 44–46) están respondidos en consulta legal del autor original, pero su verificación sigue pendiente antes de usar la memoria con datos reales.
- **Conservación:** con la memoria activada, el texto original del perfil y de cada oferta evaluada, con sus metadatos, lleva `saved_at`, la fecha de guardado en UTC, y se conserva en Qdrant y en el historial local de Mem0, dentro de `data/`. El código aplica un bloqueo de las ofertas a los 30 días y su supresión, con el borrado manual según el README, 5 años después del bloqueo (RGPD 5.1.e; LOPDGDD 32.1). Los dos plazos están pendientes de decisión de quien usa la herramienta. El perfil se reemplaza en cada ejecución. Sin memoria, ese texto no se guarda.
- **Estado de la DPIA:** el análisis de `docs/dpia.md` es del autor original (hecho el 2026-12-02 y revisado el 2026-12-03, con una revalidación del 2026-12-04 sin revisar). Quien usa este fork no lo ha revisado, ni la base jurídica, las consultas legales, las revisiones de riesgo o la aceptación del riesgo residual.
