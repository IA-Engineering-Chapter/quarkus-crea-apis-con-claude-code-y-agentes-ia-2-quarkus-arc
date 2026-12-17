# Plantillas por capa

Recurso completo de ejemplo (`Product`). Sustituye `BASE` por el package base del proyecto y adapta nombres, campos y validaciones a lo que pidió el usuario.

## Entity: `models/Product.java`

Campos privados con getters y setters. Las fechas las gestiona Hibernate y no salen en el DTO.

```java
package BASE.models;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }
}
```

## DTO: `models/dto/ProductDto.java`

Las longitudes y escalas coinciden con las columnas, para que un dato no válido dé un 400 y no un error de base de datos.

```java
package BASE.models.dto;

import java.math.BigDecimal;

import org.eclipse.microprofile.openapi.annotations.media.Schema;

import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;
import jakarta.validation.constraints.Size;

public record ProductDto(
        @Schema(readOnly = true) Long id,
        @NotBlank @Size(max = 120) String name,
        @NotNull @PositiveOrZero @Digits(integer = 10, fraction = 2) BigDecimal price) {
}
```

## Repository: `repositories/ProductRepository.java`

```java
package BASE.repositories;

import java.util.List;

import BASE.models.Product;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import io.quarkus.panache.common.Sort;

public interface ProductRepository extends PanacheRepository<Product> {

    default List<Product> findPage(int page, int size) {
        return findAll(Sort.by("id")).page(page, size).list();
    }
}
```

## Implementación: `repositories/ProductRepositoryImpl.java`

Queda vacía: existe para que CDI tenga un bean que inyectar.

```java
package BASE.repositories;

import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class ProductRepositoryImpl implements ProductRepository {
}
```

## Mapper: `services/mapper/ProductMapper.java`

```java
package BASE.services.mapper;

import BASE.models.Product;
import BASE.models.dto.ProductDto;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class ProductMapper {

    public ProductDto toDto(Product entity) {
        return new ProductDto(entity.getId(), entity.getName(), entity.getPrice());
    }

    public Product toEntity(ProductDto dto) {
        Product entity = new Product();
        updateEntity(dto, entity);
        return entity;
    }

    /** Copia los campos editables; no toca el id ni los campos que el DTO no expone. */
    public void updateEntity(ProductDto dto, Product entity) {
        entity.setName(dto.name());
        entity.setPrice(dto.price());
    }
}
```

## Service: `services/ProductService.java`

`flush()` en `update` hace que los errores de base de datos aparezcan dentro del método. La entidad está gestionada, así que no hace falta `persist`.

```java
package BASE.services;

import java.util.List;

import BASE.models.Product;
import BASE.models.dto.ProductDto;
import BASE.repositories.ProductRepository;
import BASE.services.mapper.ProductMapper;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;

@ApplicationScoped
public class ProductService {

    private final ProductRepository repository;
    private final ProductMapper mapper;

    public ProductService(ProductRepository repository, ProductMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    public List<ProductDto> list(int page, int size) {
        return repository.findPage(page, size).stream().map(mapper::toDto).toList();
    }

    public ProductDto get(Long id) {
        return mapper.toDto(find(id));
    }

    @Transactional
    public ProductDto create(ProductDto dto) {
        Product entity = mapper.toEntity(dto);
        repository.persist(entity);
        return mapper.toDto(entity);
    }

    @Transactional
    public ProductDto update(Long id, ProductDto dto) {
        Product entity = find(id);
        mapper.updateEntity(dto, entity);
        repository.flush();
        return mapper.toDto(entity);
    }

    @Transactional
    public void delete(Long id) {
        if (!repository.deleteById(id)) {
            throw notFound(id);
        }
    }

    private Product find(Long id) {
        return repository.findByIdOptional(id).orElseThrow(() -> notFound(id));
    }

    private static NotFoundException notFound(Long id) {
        return new NotFoundException("Product " + id + " not found");
    }
}
```

## Controller: `controllers/ProductController.java`

Quarkus responde 400 por sí solo cuando falla una validación.

```java
package BASE.controllers;

import java.util.List;

import org.jboss.resteasy.reactive.RestResponse;

import BASE.models.dto.ProductDto;
import BASE.services.ProductService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.ws.rs.Consumes;
import jakarta.ws.rs.DELETE;
import jakarta.ws.rs.DefaultValue;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.PUT;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.Context;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.UriInfo;

@Path("/api/products")
@Produces(MediaType.APPLICATION_JSON)
@Consumes(MediaType.APPLICATION_JSON)
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @GET
    public List<ProductDto> list(@QueryParam("page") @DefaultValue("0") @Min(0) int page,
            @QueryParam("size") @DefaultValue("20") @Min(1) @Max(100) int size) {
        return service.list(page, size);
    }

    @GET
    @Path("/{id}")
    public ProductDto get(Long id) {
        return service.get(id);
    }

    @POST
    public RestResponse<ProductDto> create(@NotNull @Valid ProductDto dto, @Context UriInfo uriInfo) {
        ProductDto created = service.create(dto);
        return RestResponse.ResponseBuilder
                .<ProductDto>created(uriInfo.getAbsolutePathBuilder().path(created.id().toString()).build())
                .entity(created)
                .build();
    }

    @PUT
    @Path("/{id}")
    public ProductDto update(Long id, @NotNull @Valid ProductDto dto) {
        return service.update(id, dto);
    }

    @DELETE
    @Path("/{id}")
    public void delete(Long id) {
        service.delete(id);
    }
}
```

## Test: `src/test/java/.../controllers/ProductControllerTest.java`

Usa PostgreSQL real mediante Dev Services.

```java
package BASE.controllers;

import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.aMapWithSize;
import static org.hamcrest.Matchers.hasItem;
import static org.hamcrest.Matchers.is;

import org.junit.jupiter.api.Test;

import io.quarkus.test.junit.QuarkusTest;
import io.restassured.http.ContentType;

@QuarkusTest
class ProductControllerTest {

    @Test
    void crud() {
        String location = given().contentType(ContentType.JSON)
                .body("{\"id\": 999, \"name\": \"Teclado\", \"price\": 25.50}")
                .when().post("/api/products")
                .then().statusCode(201)
                // Solo id, name y price: las fechas no se exponen.
                .body("$", aMapWithSize(3))
                .extract().header("Location");

        given().when().get("/api/products").then().statusCode(200).body("name", hasItem("Teclado"));

        given().contentType(ContentType.JSON).body("{\"name\": \"Mouse\", \"price\": 10}")
                .when().put(location).then().statusCode(200).body("name", is("Mouse"));
        given().when().get(location).then().statusCode(200).body("name", is("Mouse"));

        given().when().delete(location).then().statusCode(204);
        given().when().get(location).then().statusCode(404);
    }

    @Test
    void rejectsInvalidInput() {
        given().contentType(ContentType.JSON).body("{\"name\": \" \", \"price\": -1}")
                .when().post("/api/products").then().statusCode(400);
        given().contentType(ContentType.JSON)
                .when().post("/api/products").then().statusCode(400);
    }
}
```
