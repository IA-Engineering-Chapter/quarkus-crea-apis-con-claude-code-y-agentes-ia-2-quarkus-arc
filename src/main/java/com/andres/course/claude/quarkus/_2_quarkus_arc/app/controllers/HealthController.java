package com.andres.course.claude.quarkus._2_quarkus_arc.app.controllers;

import java.util.Map;

import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;

@Path("/health")
@Produces(MediaType.APPLICATION_JSON)
public class HealthController {

    @GET
    public Map<String, String> health() {
        return Map.of("status", "UP");
    }
}
