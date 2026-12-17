# quarkus-best-practices

Skill para [Claude Code](https://claude.com/claude-code) que genera proyectos [Quarkus](https://quarkus.io) organizados por capas y aplica las mismas convenciones al agregar o modificar código.

Le pides a Claude «créame una API básica en Quarkus para manejar productos» y obtienes un proyecto con controllers, services, repositories, models, DTO, mappers y tests.

> Esta rama incluye, además de la skill, el proyecto Quarkus base que generó (`2-quarkus-arc`), todavía sin recursos de negocio. Para empezar un proyecto con otro nombre, usa la rama `main`, que solo contiene la skill.

## Qué genera

| Aspecto | Valor |
|---|---|
| Origen | API oficial de [code.quarkus.io](https://code.quarkus.io) |
| Quarkus | LTS más reciente, 3.40 o superior |
| Java | 25 |
| Build | Maven con wrapper (`./mvnw`), packaging `jar` |
| Configuración | `application.properties` |
| Persistencia | Hibernate ORM con Panache y PostgreSQL |
| API | Quarkus REST con Jackson, Hibernate Validator y OpenAPI |

## Requisitos

- Claude Code
- Python 3
- JDK 25
- Docker o Podman, para que Quarkus levante PostgreSQL en desarrollo y tests
- Conexión a internet

## Uso

1. Clona esta plantilla en una carpeta con el nombre de tu proyecto, porque ese nombre será el `artifactId`:

   ```bash
   git clone -b main <url-del-repositorio> mi-api
   ```

   O copia solo la skill en un proyecto tuyo:

   ```bash
   mkdir -p mi-api/.claude/skills
   cp -r .claude/skills/quarkus-best-practices mi-api/.claude/skills/
   ```

2. Abre Claude Code en `mi-api` y pide lo que necesites:

   - «créame una API básica en Quarkus para manejar productos con nombre y precio»
   - «agrega el entity Pedido con cliente, fecha y total»
   - «agrégale a Product un campo stock que no pueda ser negativo»

3. Inicia la aplicación:

   ```bash
   ./mvnw quarkus:dev
   ```

El modo desarrollo incluye recarga en caliente:

- Dev UI: <http://localhost:8080/q/dev-ui>
- Swagger UI: <http://localhost:8080/q/swagger-ui>

### Generar solo la estructura

El script también funciona sin Claude. Desde la raíz de `mi-api`:

```bash
python3 .claude/skills/quarkus-best-practices/scripts/scaffold.py
```

El nombre del directorio se usa como `artifactId`. Con `--dry-run` muestra las decisiones sin escribir archivos, y con `--group-id` cambias el `groupId`, que por defecto es `com.andres.course.claude.quarkus`.

### Si usas Podman

Si Quarkus no encuentra un entorno Docker, indícale el socket antes de iniciar la aplicación:

```bash
export DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock
```

## Arquitectura

```
com.andres.course.claude.quarkus.{artifactId}.app
├── controllers/     endpoints REST; validan la entrada y devuelven DTO
├── services/        lógica de negocio y transacciones
│   └── mapper/      conversión entre entidades y DTO
├── repositories/    interfaces que extienden PanacheRepository
└── models/          entidades JPA
    └── dto/         records para request y response
```

- Las dependencias van en un solo sentido: controller → service → repository.
- Cada interfaz de repositorio tiene una clase vacía que la implementa, porque Panache no crea un bean a partir de una interfaz.
- Los DTO nunca incluyen campos como `password`, `created_at` o `updated_at`. Si un recurso necesita recibir un password, la skill pregunta cómo hacerlo.
- Si el `artifactId` no es válido como package de Java, se adapta: `2-mi-api` pasa a `_2_mi_api`.

## Producción

Define estas variables de entorno:

| Variable | Contenido |
|---|---|
| `DB_URL` | URL JDBC de PostgreSQL |
| `DB_USERNAME` | Usuario |
| `DB_PASSWORD` | Contraseña |

En producción la aplicación solo valida el esquema, así que las tablas deben existir antes de desplegar. Los proyectos generados no incluyen migraciones ni autenticación.

## Evaluación

Se comparó el resultado de Claude con y sin la skill en cinco tareas:

| Tarea | Con skill | Sin skill |
|---|---|---|
| Crear una API de productos | 12/12 | 3/12 |
| Agregar `User` con password | 7/9 | 7/9 |
| Agregar el campo `stock` | 5/5 | 5/5 |
| Crear una API de clientes | 12/12 | 3/12 |
| Agregar el entity `Pedido` | 9/9 | 9/9 |
| **Total de criterios cumplidos** | **45/47** | **27/47** |

La skill también se activó correctamente en las 30 pruebas de activación (15 peticiones, dos veces cada una).

Es una muestra pequeña, con una ejecución por tarea y versión. Además, muchos criterios miden las convenciones de esta skill, que la versión sin skill no conocía. Los casos están en [evals.json](.claude/skills/quarkus-best-practices/evals/evals.json).

## Estructura del repositorio

```
.
├── .gitignore
├── CLAUDE.md                            registro de la skill y reglas de activación
├── README.md
├── pom.xml
├── mvnw, mvnw.cmd, .mvn/                Maven Wrapper
├── src/main/
│   ├── java/                            packages de cada capa
│   ├── resources/application.properties
│   └── docker/                          Dockerfiles de Quarkus
└── .claude/skills/quarkus-best-practices/
    ├── SKILL.md                         instrucciones y convenciones
    ├── scripts/scaffold.py              generador del proyecto
    ├── references/layer-templates.md    recurso completo de ejemplo
    └── evals/evals.json                 casos de prueba
```
