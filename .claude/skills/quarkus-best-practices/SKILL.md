---
name: quarkus-best-practices
description: Genera proyectos Quarkus (Java 25, Maven, LTS) desde code.quarkus.io con capas controllers, services, repositories y models, y define las convenciones para todo el código Quarkus del proyecto. Usa esta skill siempre que el usuario pida crear una API básica, un CRUD, un microservicio o un proyecto Quarkus, y también cuando pida crear, agregar o modificar un entity, repository, service, controller, endpoint, DTO o mapper en un proyecto Quarkus, aunque no mencione la skill ni las "buenas prácticas".
---

# Quarkus best practices

Hay dos flujos. Mira si existe `pom.xml` en el workspace:

- **No existe**: genera el proyecto (sección 1) y, si el usuario pidió algún recurso, agrégalo después (sección 2).
- **Existe**: ve directo a la sección 2. No regeneres el proyecto.

En ambos casos, comprueba al terminar que la skill esté registrada en `CLAUDE.md` (sección 4).

## 1. Generar el proyecto

Desde la raíz del workspace:

```bash
python3 <ruta-de-esta-skill>/scripts/scaffold.py
```

El script descarga el proyecto de la API de https://code.quarkus.io en el directorio actual, sin sobrescribir archivos existentes, e imprime la versión, el artifactId y el package elegidos. Con `--dry-run` solo muestra esas decisiones. Úsalo en vez de armar la URL a mano, porque resuelve varios detalles:

| Tema | Qué hace |
|---|---|
| Versión | Elige la LTS más reciente `>= 3.40` compatible con Java 25. Una versión mayor que no es LTS solo se usa si el usuario la pide: `--stream 4.0`. |
| `artifactId` | Es el nombre del directorio. Quarkus Code rechaza los que empiezan con un dígito, así que descarga con un nombre provisional y luego corrige el `pom.xml`. |
| Package base | `com.andres.course.claude.quarkus.{artifactId}.app`. Java no admite guiones ni un dígito inicial, así que se aplica la convención de Java: `2-mi-api` → `_2_mi_api`. |
| Packaging | Quarkus Code puede generar `<packaging>quarkus</packaging>`; el script lo cambia a `jar` y agrega los `executions` del plugin, sin los cuales no se construiría la aplicación. |
| Dependencias | `quarkus-rest-jackson`, `quarkus-arc`, `quarkus-hibernate-validator`, `quarkus-smallrye-openapi`, `quarkus-hibernate-orm-panache`, `quarkus-jdbc-postgresql`; para tests, `quarkus-junit` y `rest-assured`. |
| Configuración | `application.properties` (no YAML), con credenciales de producción tomadas de variables de entorno. |
| Maven Wrapper | `.mvn/wrapper/`, `./mvnw` y `./mvnw.cmd`. |

Después:

1. Comprueba que Maven use JDK 25 (`./mvnw -v`). Si no, busca uno instalado (por ejemplo `ls ~/.sdkman/candidates/java`) y pásalo solo a ese comando: `JAVA_HOME=<jdk-25> ./mvnw ...`. No cambies el Java global del usuario; dile cómo hacerlo.
2. Registra la skill en `CLAUDE.md` (sección 4).
3. Verifica (sección 3).

Si no hay red, o el script falla, informa el error. No escribas a mano un `pom.xml` que aparente venir de Quarkus Code.

## 2. Crear o modificar recursos

Antes de escribir una capa, lee [references/layer-templates.md](references/layer-templates.md): tiene un recurso completo, probado, para adaptar. Toma el package base del código existente y respeta las convenciones que el proyecto ya tenga.

```
{base}/
├── controllers/     ProductController
├── services/        ProductService
│   └── mapper/      ProductMapper
├── repositories/    ProductRepository (interface), ProductRepositoryImpl
└── models/          Product (entity)
    └── dto/         ProductDto (record)
```

Las dependencias van en un solo sentido: controller → service → repository.

- **Controller**: solo endpoints REST. Valida la entrada con `@Valid`, delega en el service y devuelve DTO. No inyecta repositorios ni toca entidades, para que la base de datos pueda cambiar sin romper el contrato HTTP.
- **Service**: lógica de negocio, `@Transactional` en las escrituras, coordinación de repositorios y conversión entre entidad y DTO mediante el mapper.
- **Repository**: una `interface` que extiende `PanacheRepository<Entity>`, donde van las consultas como métodos `default`. Con las dependencias base, Panache no crea un bean a partir de una interfaz (a diferencia de Spring Data), así que necesita además una clase vacía `@ApplicationScoped` que la implemente; sin ella el proyecto no compila. Los services inyectan la interfaz.
- **DTO**: un `record` único por recurso, para request y response, con las validaciones. El `id` es de solo lectura: se ignora si llega en el body.
- **Mapper**: clase `@ApplicationScoped` con `toDto(entity)` y `toEntity(dto)` explícitos, más `updateEntity(dto, entity)` para los PUT. Actualizar la entidad ya cargada evita borrar los campos que el DTO no lleva.

**Campos sensibles.** El DTO nunca incluye `password`, `created_at`, `updated_at`, `create_at`, `update_at` ni sus formas camelCase, ni otros secretos equivalentes (tokens, hashes). Como el mismo DTO se usa para la entrada, un campo como `password` no puede llegar por él. Si el recurso lo necesita, no lo agregues al DTO ni inventes un valor: explícaselo al usuario y pregúntale cómo quiere recibirlo. Si se guarda, siempre con hash.

Al **modificar** un recurso, revisa toda la cadena: un campo nuevo en la entidad suele afectar DTO, mapper (en los tres métodos), tests y esquema de la base de datos. Cambia solo lo que haga falta.

Si el usuario pide una sola capa, crea esa y lo mínimo para que compile, y dile qué falta para completar el recurso.

## 3. Ejecutar y verificar

Para iniciar la aplicación en local, el comando por defecto es:

```bash
./mvnw quarkus:dev
```

Dev Mode ya trae Live Coding, Hot Reload y Dev UI; no hay que configurar nada:

- Dev UI: http://localhost:8080/q/dev-ui
- Swagger UI: http://localhost:8080/q/swagger-ui
- OpenAPI: http://localhost:8080/q/openapi

En dev y test, Dev Services levanta PostgreSQL en un contenedor, por lo que necesita Docker o Podman en marcha. No definas `quarkus.datasource.jdbc.url` sin el prefijo `%prod.`: eso desactiva Dev Services. Si con Podman falla con `Could not find a valid Docker environment`, indica su socket en el comando: `DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock ./mvnw ...`. Sin contenedores, usa un PostgreSQL existente con `%dev.quarkus.datasource.jdbc.url`.

Antes de dar el trabajo por terminado ejecuta `./mvnw verify`. `quarkus:dev` no termina solo: si lo usas para comprobar algo, lánzalo en segundo plano y detenlo al acabar. Si algo no se pudo verificar (por ejemplo, porque no hay contenedores), dilo.

## 4. Registrar en CLAUDE.md

El `CLAUDE.md` de la raíz del proyecto debe contener estas dos secciones. Créalo si no existe; si existe, conserva su contenido y agrega solo lo que falte, sin duplicar.

```markdown
## Available skills

- `quarkus-best-practices` (`.claude/skills/quarkus-best-practices/SKILL.md`): genera proyectos Quarkus con capas controllers, services, repositories y models, y define las convenciones de código.

## Skill trigger rules

Usa `quarkus-best-practices` antes de escribir código cuando el usuario pida:

- crear una API básica, un CRUD o un proyecto Quarkus;
- crear, agregar o modificar un entity, repository, service o controller de Quarkus (también sus DTO y mappers).

Para iniciar la aplicación en local, usa `./mvnw quarkus:dev`.
```
