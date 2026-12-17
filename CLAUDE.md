# CLAUDE.md

## Available skills

- `quarkus-best-practices` (`.claude/skills/quarkus-best-practices/SKILL.md`): genera proyectos Quarkus con capas controllers, services, repositories y models, y define las convenciones de código.

## Skill trigger rules

Usa `quarkus-best-practices` antes de escribir código cuando el usuario pida:

- crear una API básica, un CRUD o un proyecto Quarkus;
- crear, agregar o modificar un entity, repository, service o controller de Quarkus (también sus DTO y mappers).

Para iniciar la aplicación en local, usa `./mvnw quarkus:dev`.
