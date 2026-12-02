# Constitución

## Objetivo

Ayuda personal de búsqueda de empleo que recolecta y filtra ofertas de LinkedIn para una persona. El objetivo previsto es una lista diaria de hasta cinco ofertas con scoring local; hoy cubre recolección y filtrado determinista. No es un servicio multiusuario.

## Alcance

Entra: una persona en su Mac; ofertas de LinkedIn; perfil local; criterios locales; sesión de Chrome dedicada; filtros deterministas; documentación local; agentes del repositorio. Queda fuera: login automatizado, cualquier acción en LinkedIn, decisiones sobre personas, servicio remoto, datos de menores, scoring o IA hasta una issue que lo implemente y revise.

## Principios

- El dominio no hace entrada ni salida.
- Capas claras: dominio, aplicación, infraestructura y shared; composición única.
- Playwright solo en `infrastructure/browser/`; LangChain/LangGraph solo en `infrastructure/ai/`; PyYAML solo en `infrastructure/storage/`.
- Coste cero; modelos en nube que funcionan en la región configurada; sin servicio externo de IA salvo lo decidido por la persona.
- Privacidad: ficheros reales fuera de git; sin secretos en logs ni errores; puertos locales; solo lectura en LinkedIn; trazas locales de Langfuse con retención de 30 días y borrado inmediato con `setup-langfuse reset --drop-data`.
- Honestidad: no afirmar cumplimiento legal; huecos declarados; no inventar datos.

## Datos personales

- **Rol en el tratamiento:** responsable
- **Interesados:** la persona que configura y usa el proyecto y, desde la issue #18, las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que mencionan personas sí se tratan como datos personales de terceros: su carácter profesional y su publicidad no excluyen el tratamiento (respuesta CL-01, 2026-12-02). No se tratan datos de menores de 14 años.
- **Base jurídica:** interés legítimo (RGPD 6.1.f) — la búsqueda de empleo de la persona usuaria. El test de tres partes (considerando 47) está documentado en docs/dpia.md.
- **Categorías especiales:** no
- **Estado de la DPIA:** hecha (2026-12-02), revalidada (2026-12-02) por la issue #18 al entrar los reclutadores como terceros
