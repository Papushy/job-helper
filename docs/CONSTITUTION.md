# Constitución

## Objetivo

Ayuda personal de búsqueda de empleo que recolecta y filtra ofertas de LinkedIn para una persona. La herramienta lista hasta cinco ofertas al día con una puntuación determinista, y cubre también la recolección y el filtrado. Los embeddings de la memoria usan la API de OpenCode; el chat queda configurado, pero el guardado no lo llama. No es un servicio multiusuario.

## Alcance

Entra: una persona en su Mac; ofertas de LinkedIn; perfil local; criterios locales; sesión de Chrome dedicada; filtros y puntuación deterministas; shortlist diaria; memoria semántica con Mem0 y Qdrant local; la API de OpenCode para el chat y los embeddings, declarada en «Datos personales»; documentación local; agentes del repositorio. Queda fuera: login automatizado, cualquier acción en LinkedIn, decisiones sobre personas, perfilado de personas, servicio remoto, datos de menores y cualquier servicio de IA distinto de la API de OpenCode.

## Principios

- El dominio no hace entrada ni salida.
- Capas claras: dominio, aplicación, infraestructura y shared; composición única en `job_helper.bootstrap`.
- Playwright solo en `infrastructure/browser/`; LangChain/LangGraph solo en `infrastructure/ai/`; PyYAML solo en `infrastructure/storage/`.
- Coste: la API de OpenCode cobra por uso en el chat y los embeddings. Es la elección de la persona y sustituye al modelo local de Ollama previsto, así que el coste deja de ser cero en esas partes. La puntuación no usa modelos y no tiene coste de API.
- Sin servicio externo de IA distinto de la API de OpenCode, salvo lo que decida la persona.
- Privacidad: ficheros reales fuera de git; sin secretos en logs ni errores; puertos locales; solo lectura en LinkedIn; trazas locales de Langfuse con retención de 30 días y borrado inmediato con `setup-langfuse reset --drop-data`.
- Honestidad: no afirmar cumplimiento legal; huecos declarados; no inventar datos.

## Datos personales

- **Rol en el tratamiento:** responsable
- **Interesados:** la persona que configura y usa el proyecto y, desde la issue #18, las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que mencionan personas sí se tratan como datos personales de terceros: su carácter profesional y su publicidad no excluyen el tratamiento (respuesta CL-01, 2026-12-02). No se tratan datos de menores de 14 años.
- **Base jurídica:** interés legítimo (RGPD 6.1.f) — la búsqueda de empleo de la persona usuaria. El test de tres partes (considerando 47) está documentado en docs/dpia.md.
- **Categorías especiales:** no
- **Encargados:** la API de OpenCode, como encargada del tratamiento (RGPD 28), para los embeddings de la memoria. El chat no recibe el texto al guardar. Recibe el texto del perfil y, por cada oferta evaluada, su título y su descripción. El ID de LinkedIn, la empresa, la URL y el total de encaje se guardan como metadatos locales en Mem0, con el mismo plazo de 30 días y el borrado manual. Nunca recibe `hiring_contact`, y ese contacto no se persiste. Sus subencargados son OpenAI para los embeddings y los que la API declare. El contrato de encargo y las garantías de transferencia (RGPD 28.3, 44–46) se verifican antes de usar datos reales (CL-02, respondida; verificación pendiente).
- **Conservación:** el texto original del perfil y de cada oferta evaluada, con sus metadatos, se conserva 30 días en Qdrant y en el historial local de Mem0, dentro de `data/` (RGPD 5.1.e). El borrado es manual, según el README (CL-03, respondida). El perfil se reemplaza en cada ejecución.
- **Estado de la DPIA:** hecha (2026-12-02), revalidada (2026-12-02) por la issue #18 al entrar los reclutadores como terceros, y revalidada (2026-12-03) por la issue #20 al entrar la API de OpenCode y la memoria semántica, y revalidada (2026-12-03) al añadir los estados rechazado y aplicado con su fecha de marcado
