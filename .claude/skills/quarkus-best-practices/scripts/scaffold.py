#!/usr/bin/env python3
"""Genera un proyecto Quarkus por capas usando la API de https://code.quarkus.io."""
import argparse
import io
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

API = "https://code.quarkus.io/api"
MIN_VERSION = (3, 40)
PLACEHOLDER = "quarkus-scaffold-tmp"
# quarkus-arc no se pide: la API lo rechaza como parametro, pero siempre lo incluye en el pom.
EXTENSIONS = ["quarkus-rest-jackson", "quarkus-hibernate-validator", "quarkus-smallrye-openapi",
              "quarkus-hibernate-orm-panache", "quarkus-jdbc-postgresql"]
PACKAGES = {
    "controllers": "Endpoints REST: validan la entrada, delegan en services y devuelven DTO.",
    "services": "Logica de negocio, transacciones y conversion entre entidades y DTO.",
    "services.mapper": "Mappers explicitos entre entidades y DTO.",
    "repositories": "Acceso a datos: interfaces que extienden PanacheRepository.",
    "models": "Entidades JPA.",
    "models.dto": "DTO (records) compartidos por request y response, sin campos sensibles.",
}
JAVA_KEYWORDS = set(
    "abstract assert boolean break byte case catch char class const continue default do double else "
    "enum extends final finally float for goto if implements import instanceof int interface long "
    "native new package private protected public return short static strictfp super switch "
    "synchronized this throw throws transient try void volatile while true false null _".split())
PROPERTIES = """\
# En dev y test no se define la URL: Dev Services levanta PostgreSQL en un contenedor.
quarkus.datasource.db-kind=postgresql
%prod.quarkus.datasource.jdbc.url=${DB_URL}
%prod.quarkus.datasource.username=${DB_USERNAME}
%prod.quarkus.datasource.password=${DB_PASSWORD}

# Esquema: se recrea en dev y test; en produccion solo se valida.
%dev.quarkus.hibernate-orm.schema-management.strategy=drop-and-create
%test.quarkus.hibernate-orm.schema-management.strategy=drop-and-create
%prod.quarkus.hibernate-orm.schema-management.strategy=validate
%dev.quarkus.hibernate-orm.log.sql=true

quarkus.smallrye-openapi.info-title=@ARTIFACT@ API
"""
EXECUTIONS = """
                <executions>
                    <execution>
                        <goals>
                            <goal>build</goal>
                            <goal>generate-code</goal>
                            <goal>generate-code-tests</goal>
                        </goals>
                    </execution>
                </executions>"""
REST_ASSURED = """        <dependency>
            <groupId>io.rest-assured</groupId>
            <artifactId>rest-assured</artifactId>
            <scope>test</scope>
        </dependency>
"""


def fetch(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        sys.exit(f"ERROR: code.quarkus.io respondio {error.code}: {error.read().decode(errors='replace')[:500]}")
    except OSError as error:
        sys.exit(f"ERROR: no se pudo conectar con code.quarkus.io: {error}")


def version_key(stream):
    return tuple(int(n) for n in re.findall(r"\d+", stream["platformVersion"]))


def pick_stream(streams, java, wanted=None):
    if wanted:
        for stream in streams:
            if wanted in (stream["key"], stream["key"].split(":")[-1]):
                if java not in stream["javaCompatibility"]["versions"]:
                    sys.exit(f"ERROR: el stream {wanted} no admite Java {java}.")
                return stream
        sys.exit(f"ERROR: stream {wanted} no disponible: {', '.join(s['key'] for s in streams)}")
    candidates = [s for s in streams
                  if s["lts"] and s["status"] == "FINAL" and version_key(s)[:2] >= MIN_VERSION
                  and java in s["javaCompatibility"]["versions"]]
    if not candidates:
        sys.exit(f"ERROR: no hay una LTS >= {'.'.join(map(str, MIN_VERSION))} con Java {java}; elige una con --stream.")
    return max(candidates, key=version_key)


def package_segment(artifact_id):
    """Convencion de Java para nombres no validos: '2-mi-api' -> '_2_mi_api'."""
    segment = re.sub(r"[^a-z0-9_]", "_", artifact_id.lower())
    if segment[0].isdigit():
        segment = "_" + segment
    return segment + "_" if segment in JAVA_KEYWORDS else segment


def replace_once(text, old, new, what):
    if text.count(old) != 1:
        sys.exit(f"ERROR: el pom de Quarkus Code cambio de formato ({what}); no se escribio nada.")
    return text.replace(old, new)


def adapt_pom(pom, artifact_id):
    pom = replace_once(pom, f"<artifactId>{PLACEHOLDER}</artifactId>",
                       f"<artifactId>{artifact_id}</artifactId>", "artifactId")
    if "<packaging>quarkus</packaging>" in pom:
        pom = pom.replace("<packaging>quarkus</packaging>", "<packaging>jar</packaging>")
        plugin = re.compile(r"(<artifactId>quarkus-maven-plugin</artifactId>(?:(?!</plugin>).)*?"
                            r"<extensions>true</extensions>)((?:(?!</plugin>).)*</plugin>)", re.S)
        match = plugin.search(pom)
        if not match:
            sys.exit("ERROR: no se encontro quarkus-maven-plugin en el pom; no se escribio nada.")
        if "<executions>" not in match.group(0):
            pom = pom[:match.end(1)] + EXECUTIONS + pom[match.end(1):]
    elif "<packaging>" not in pom:
        pom = re.sub(r"(<version>[^<]+</version>)", r"\1\n    <packaging>jar</packaging>", pom, count=1)
    if "<artifactId>rest-assured</artifactId>" not in pom:
        end = pom.rindex("    </dependencies>", 0, pom.index("<build>"))
        pom = pom[:end] + REST_ASSURED + pom[end:]
    missing = [e for e in EXTENSIONS + ["quarkus-arc"] if f"<artifactId>{e}</artifactId>" not in pom]
    if missing:
        sys.exit(f"ERROR: faltan dependencias en el pom generado: {', '.join(missing)}")
    return pom


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", default=".", help="raiz del proyecto (por defecto, el directorio actual)")
    parser.add_argument("--artifact-id", help="por defecto, el nombre del directorio")
    parser.add_argument("--group-id", default="com.andres.course.claude.quarkus")
    parser.add_argument("--java", type=int, default=25)
    parser.add_argument("--stream", help="fuerza un stream, p. ej. 4.0 (por defecto, la LTS mas reciente)")
    parser.add_argument("--dry-run", action="store_true", help="muestra las decisiones sin escribir nada")
    args = parser.parse_args()

    root = Path(args.dir).resolve()
    if (root / "pom.xml").exists():
        sys.exit(f"ERROR: ya existe {root / 'pom.xml'}; no se regenera el proyecto.")
    artifact_id = re.sub(r"[^A-Za-z0-9_.-]+", "-", args.artifact_id or root.name).strip("-.")
    if not artifact_id:
        sys.exit("ERROR: no se pudo obtener un artifactId; indica --artifact-id.")
    base = f"{args.group_id}.{package_segment(artifact_id)}.app"
    stream = pick_stream(json.loads(fetch(f"{API}/streams")), args.java, args.stream)

    print(f"Quarkus:    {stream['platformVersion']}{' LTS' if stream['lts'] else ' (no LTS)'}")
    print(f"Java:       {args.java}")
    print(f"Maven:      {args.group_id}:{artifact_id}")
    print(f"Package:    {base}")
    print(f"Directorio: {root}")
    if args.dry_run:
        return

    query = urllib.parse.urlencode(
        [("S", stream["key"]), ("b", "MAVEN"), ("g", args.group_id), ("a", PLACEHOLDER),
         ("j", args.java), ("nc", "true")] + [("e", e) for e in EXTENSIONS])
    files = {}
    with zipfile.ZipFile(io.BytesIO(fetch(f"{API}/download?{query}"))) as archive:
        for info in archive.infolist():
            path = PurePosixPath(info.filename)
            if info.is_dir():
                continue
            if path.is_absolute() or ".." in path.parts or path.parts[0] != PLACEHOLDER:
                sys.exit(f"ERROR: ruta inesperada en el zip: {info.filename}")
            files[str(PurePosixPath(*path.parts[1:]))] = archive.read(info)

    files["pom.xml"] = adapt_pom(files["pom.xml"].decode(), artifact_id).encode()
    for name in files:
        if name != "pom.xml":
            files[name] = files[name].replace(PLACEHOLDER.encode(), artifact_id.encode())
    files["src/main/resources/application.properties"] = PROPERTIES.replace("@ARTIFACT@", artifact_id).encode()
    for package, doc in PACKAGES.items():
        name = f"{base}.{package}"
        files[f"src/main/java/{name.replace('.', '/')}/package-info.java"] = \
            f"/** {doc} */\npackage {name};\n".encode()

    skipped = []
    for name, content in sorted(files.items()):
        target = root / name
        if target.exists():
            skipped.append(name)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        if name in ("mvnw", "mvnw.cmd"):
            target.chmod(0o755)
    print(f"\nEscritos {len(files) - len(skipped)} archivos.")
    if skipped:
        print("Ya existian y no se tocaron (revisa si hay que combinarlos): " + ", ".join(skipped))
    print("Siguiente paso: ./mvnw quarkus:dev")


if __name__ == "__main__":
    main()
