# Constitución

## Objetivo

Ayuda personal de búsqueda de empleo que recolecta y filtra ofertas de LinkedIn para una persona. La herramienta lista hasta cinco ofertas al día con una puntuación determinista, y cubre también la recolección y el filtrado. No es un servicio multiusuario.

## Alcance

Entra: una persona en su equipo, con Windows o macOS; ofertas de LinkedIn; perfil local; criterios locales; sesión de Chrome dedicada, abierta a mano con un script; escritura en la caja de búsqueda y en la caja de ubicación del filtro de LinkedIn, y clics en los filtros de ubicación y fecha; filtros y puntuación deterministas; shortlist diaria; documentación local; agentes del repositorio. Queda fuera: login automatizado, clics en resultados de LinkedIn, escritura en cualquier otro campo de LinkedIn, decisiones sobre personas, perfilado de personas, servicio remoto, datos de menores y cualquier servicio de IA.

## Principios

- El dominio no hace entrada ni salida.
- Capas claras: dominio, aplicación, infraestructura y shared; composición única en `job_helper.bootstrap`.
- Playwright solo en `infrastructure/browser/`; LangChain/LangGraph solo en `infrastructure/ai/`; PyYAML solo en `infrastructure/storage/`.
- Coste: sin claves ni servicios de pago. La puntuación no usa modelos.
- Sin servicio externo de IA, salvo lo que decida quien usa la herramienta.
- Privacidad: ficheros reales fuera de git; sin secretos en logs ni errores; puertos locales; en LinkedIn solo se escribe en la caja de búsqueda y en la caja de ubicación del filtro, y solo se hace clic en los filtros; telemetría de Langfuse opcional, local, con retención de 30 días y borrado inmediato con `setup-langfuse reset --drop-data`.
- Honestidad: no afirmar cumplimiento legal; huecos declarados; no inventar datos.
- Riesgo de LinkedIn: escribir en las cajas de LinkedIn y hacer clic en sus filtros puede contar como automatización que sus condiciones de uso no permiten. La aceptación de ese riesgo corresponde a quien usa la herramienta, y nadie la da en su nombre. No hay consulta legal sobre él.

## Datos personales

- **Rol en el tratamiento:** responsable
- **Interesados:** la persona que configura y usa el proyecto y las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que mencionan personas sí se tratan como datos personales de terceros: su carácter profesional y su publicidad no excluyen el tratamiento (consulta legal del autor original, respondida el 2026-12-02). No se tratan datos de menores de 14 años.
- **Base jurídica:** interés legítimo (RGPD 6.1.f) — la búsqueda de empleo de la persona usuaria. El test de tres partes (considerando 47) está documentado en `docs/dpia.md`. Es el análisis del autor original, sin revisión de quien usa este fork.
- **Categorías especiales:** no
- **Encargados:** ninguno. Los datos no se envían a ningún servicio externo. `hiring_contact` no se persiste.
- **Conservación:** el perfil y los criterios son ficheros locales de la persona. La descripción de las ofertas no se guarda en disco; el estado de las ofertas (ID, estado y fecha) y el log de ejecuciones se conservan en `data/` hasta que la persona los borra a mano (RGPD 5.1.e; LOPDGDD 32.1).
- **Estado de la DPIA:** el análisis de `docs/dpia.md` es del autor original (hecho el 2026-12-02 y revisado el 2026-12-03, con una revalidación del 2026-12-04 sin revisar). Quien usa este fork no lo ha revisado, ni la base jurídica, las consultas legales, las revisiones de riesgo o la aceptación del riesgo residual.
