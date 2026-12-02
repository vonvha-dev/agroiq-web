package pe.agroiq;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;

@RestController
public class HealthController {
    private final JdbcTemplate jdbc;
    private final RestClient ai;

    public HealthController(JdbcTemplate jdbc, @Value("${agroiq.ai-base-url}") String aiUrl) {
        this.jdbc = jdbc;
        var factory = new JdkClientHttpRequestFactory(HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3)).build());
        factory.setReadTimeout(Duration.ofSeconds(5));
        this.ai = RestClient.builder().baseUrl(aiUrl).requestFactory(factory).build();
    }

    @GetMapping("/api/health")
    public ResponseEntity<Map<String, Object>> health() {
        var result = new LinkedHashMap<String, Object>();
        result.put("service", "agroiq-backend");
        boolean dbOk = false;
        boolean aiOk = false;
        try {
            String version = jdbc.queryForObject("SELECT value FROM app_metadata WHERE key = ?", String.class, "schema_version");
            dbOk = "3".equals(version);
            result.put("database", Map.of("status", dbOk ? "UP" : "DOWN", "schemaVersion", version == null ? "unknown" : version));
        } catch (Exception ex) {
            result.put("database", Map.of("status", "DOWN"));
        }
        try {
            Map<?, ?> info = ai.get().uri("/health").retrieve().body(Map.class);
            aiOk = info != null && "UP".equals(info.get("status"));
            result.put("ai", info == null ? Map.of("status", "DOWN") : info);
        } catch (Exception ex) {
            result.put("ai", Map.of("status", "DOWN"));
        }
        result.put("status", dbOk && aiOk ? "UP" : "DOWN");
        return ResponseEntity.status(dbOk && aiOk ? 200 : 503).body(result);
    }
}
