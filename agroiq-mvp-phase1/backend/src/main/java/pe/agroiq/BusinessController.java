package pe.agroiq;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.LocalDate;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.*;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;
import pe.agroiq.SecurityConfig.User;

@RestController
@RequestMapping("/api")
public class BusinessController {
    private final JdbcTemplate db;
    private final BCryptPasswordEncoder encoder;
    private final ObjectMapper json;
    private final RestClient ai;
    private final SecureRandom random = new SecureRandom();
    private static final Set<String> CATEGORIES = Set.of("dm","dp","pl","cp","ox");
    public BusinessController(JdbcTemplate db, BCryptPasswordEncoder encoder, ObjectMapper json, @Value("${agroiq.ai-base-url}") String aiUrl) {
        this.db=db; this.encoder=encoder; this.json=json;
        var factory=new JdkClientHttpRequestFactory(HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build());
        factory.setReadTimeout(Duration.ofSeconds(90));
        ai=RestClient.builder().baseUrl(aiUrl).requestFactory(factory).build();
    }
    static String sha(byte[] bytes) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)); }
        catch(Exception ex) { throw new IllegalStateException(ex); }
    }
    static ResponseStatusException error(HttpStatus s,String m) { return new ResponseStatusException(s,m); }
    static String required(String s,int max) { if(s==null||s.isBlank()||s.length()>max) throw error(HttpStatus.BAD_REQUEST,"Campo requerido o demasiado largo"); return s.strip(); }
    static String email(String s) { String e=required(s,254).toLowerCase(Locale.ROOT); if(!e.matches("[^\\s@]+@[^\\s@]+\\.[^\\s@]+")) throw error(HttpStatus.BAD_REQUEST,"Correo inválido"); return e; }
    static String password(String s) { if(s==null||s.length()<12||s.getBytes(StandardCharsets.UTF_8).length>72) throw error(HttpStatus.BAD_REQUEST,"Contraseña: mínimo 12 caracteres y máximo 72 bytes"); return s; }
    static void role(User u,String... roles) { if(u==null || !Arrays.asList(roles).contains(u.role())) throw error(HttpStatus.FORBIDDEN,"Sin permiso para esta operación"); }
    static void packing(User u) { role(u,"SUPERVISOR","OPERARIO"); }
    @Bean ApplicationRunner initAdmin(@Value("${AGROIQ_ADMIN_EMAIL:admin@agroiq.local}") String mail,@Value("${AGROIQ_ADMIN_PASSWORD:}") String pass) {
        return args -> {
            if(db.queryForObject("SELECT count(*) FROM app_users WHERE role='ADMIN'",Integer.class)>0) return;
            db.update("INSERT INTO app_users(id,email,full_name,password_hash,role,status) VALUES(?,?,?,?,'ADMIN','APPROVED')",UUID.randomUUID(),email(mail),"Administrador AgroIQ",encoder.encode(password(pass)));
        };
    }
    public record Registration(String email,String name,String password,String company,String role) {}
    @PostMapping("/auth/register") @ResponseStatus(HttpStatus.CREATED)
    public Map<String,String> register(@RequestBody Registration r) {
        if(!Set.of("SUPERVISOR","OPERARIO","COMPRADOR").contains(Objects.toString(r.role(),""))) throw error(HttpStatus.BAD_REQUEST,"Rol inválido");
        db.update("INSERT INTO app_users(id,email,full_name,password_hash,role,status,requested_company) VALUES(?,?,?,?,?,'PENDING',?)",UUID.randomUUID(),email(r.email()),required(r.name(),150),encoder.encode(password(r.password())),r.role(),required(r.company(),180));
        return Map.of("status","PENDING");
    }
    public record Login(String email,String password) {}
    @PostMapping("/auth/login")
    public Map<String,Object> login(@RequestBody Login r) {
        var rows=db.queryForList("SELECT u.*,c.name AS company_name FROM app_users u LEFT JOIN companies c ON c.id=u.company_id WHERE email=?",email(r.email()));
        if(rows.isEmpty()||r.password()==null||r.password().getBytes(StandardCharsets.UTF_8).length>72||!encoder.matches(r.password(),(String)rows.getFirst().get("password_hash"))) throw error(HttpStatus.UNAUTHORIZED,"Correo o contraseña incorrectos");
        var a=rows.getFirst();
        if(!"APPROVED".equals(a.get("status"))) throw error(HttpStatus.FORBIDDEN,"Cuenta pendiente de aprobación o rechazada");
        var u=new User((UUID)a.get("id"),(String)a.get("email"),(String)a.get("full_name"),(String)a.get("role"),(UUID)a.get("company_id"),(String)a.get("company_name"));
        byte[] bytes=new byte[32]; random.nextBytes(bytes); String token=HexFormat.of().formatHex(bytes);
        db.update("DELETE FROM auth_tokens WHERE expires_at<=now()");
        db.update("INSERT INTO auth_tokens VALUES(?,?,now()+interval '12 hours')",sha(token.getBytes(StandardCharsets.UTF_8)),u.id());
        return Map.of("token",token,"user",u);
    }
    @GetMapping("/auth/me") public User me(@AuthenticationPrincipal User u) { return u; }
    @PostMapping("/auth/logout") @ResponseStatus(HttpStatus.NO_CONTENT)
    public void logout(@RequestHeader("Authorization") String header) { db.update("DELETE FROM auth_tokens WHERE token_hash=?",sha(header.substring(7).getBytes(StandardCharsets.UTF_8))); }
    @GetMapping("/admin/registrations") public List<Map<String,Object>> registrations(@AuthenticationPrincipal User u) {
        role(u,"ADMIN"); return db.queryForList("SELECT id,email,full_name AS name,role,requested_company AS company,status FROM app_users WHERE status='PENDING' ORDER BY created_at");
    }
    @PostMapping("/admin/registrations/{id}/approve") @Transactional
    public Map<String,String> approve(@AuthenticationPrincipal User u,@PathVariable UUID id) {
        role(u,"ADMIN"); var rows=db.queryForList("SELECT requested_company,role FROM app_users WHERE id=? AND status='PENDING' FOR UPDATE",id);
        if(rows.isEmpty()) throw error(HttpStatus.NOT_FOUND,"Solicitud pendiente no encontrada");
        var row=rows.getFirst(); String name=(String)row.get("requested_company"),kind="COMPRADOR".equals(row.get("role"))?"BUYER":"PACKING";
        String norm=name.strip().toLowerCase(Locale.ROOT);
        db.update("INSERT INTO companies(id,name,normalized_name,kind) VALUES(?,?,?,?) ON CONFLICT(kind,normalized_name) DO NOTHING",UUID.randomUUID(),name,norm,kind);
        UUID company=db.queryForObject("SELECT id FROM companies WHERE kind=? AND normalized_name=?",UUID.class,kind,norm);
        db.update("UPDATE app_users SET status='APPROVED',company_id=? WHERE id=?",company,id);
        return Map.of("status","APPROVED");
    }
    @PostMapping("/admin/registrations/{id}/reject") public Map<String,String> reject(@AuthenticationPrincipal User u,@PathVariable UUID id) {
        role(u,"ADMIN"); if(db.update("UPDATE app_users SET status='REJECTED' WHERE id=? AND status='PENDING'",id)==0) throw error(HttpStatus.NOT_FOUND,"Solicitud pendiente no encontrada"); return Map.of("status","REJECTED");
    }
    private static final String BATCH_SELECT="""
        SELECT b.id,c.name AS packing,b.origin,b.reception_date AS "fechaRecepcion",b.weight_kg AS "pesoKg",b.notes AS observaciones,
        b.created_at::text AS "creadoEn",u.full_name AS responsable,
        (SELECT count(*) FROM inspections i WHERE i.batch_id=b.id) AS total,
        (SELECT count(*) FROM inspections i WHERE i.batch_id=b.id AND i.final_category IS NOT NULL) AS revisadas
        FROM batches b JOIN companies c ON c.id=b.company_id JOIN app_users u ON u.id=b.created_by
        """;
    @GetMapping("/batches") public List<Map<String,Object>> batches(@AuthenticationPrincipal User u) { packing(u);return db.queryForList(BATCH_SELECT+" WHERE b.company_id=? ORDER BY b.created_at DESC",u.companyId()); }
    private Map<String,Object> owned(User u,String id) {
        packing(u); var rows=db.queryForList(BATCH_SELECT+" WHERE b.company_id=? AND b.id=?",u.companyId(),id);
        if(rows.isEmpty()) throw error(HttpStatus.NOT_FOUND,"Lote no encontrado"); return rows.getFirst();
    }
    @GetMapping("/batches/{id}") public Map<String,Object> batch(@AuthenticationPrincipal User u,@PathVariable String id) {return owned(u,id);}
    public record NewBatch(String origin,LocalDate fechaRecepcion,BigDecimal pesoKg,String observaciones) {}
    @PostMapping("/batches") @Transactional @ResponseStatus(HttpStatus.CREATED)
    public Map<String,Object> create(@AuthenticationPrincipal User u,@RequestBody NewBatch r) {
        packing(u); if(r.fechaRecepcion()==null||r.pesoKg()==null||r.pesoKg().signum()<=0||r.pesoKg().compareTo(new BigDecimal("100000000"))>0||r.pesoKg().scale()>3) throw error(HttpStatus.BAD_REQUEST,"Fecha o peso inválidos");
        String note=Objects.toString(r.observaciones(),""); if(note.length()>2000) throw error(HttpStatus.BAD_REQUEST,"Observación demasiado larga");
        long seq=Objects.requireNonNull(db.queryForObject("SELECT nextval('batch_code_seq')",Long.class));
        String id=String.format(Locale.ROOT,"LT-%d-%04d",LocalDate.now(java.time.ZoneId.of("America/Lima")).getYear(),seq);
        db.update("INSERT INTO batches(id,company_id,reception_date,weight_kg,origin,notes,created_by) VALUES(?,?,?,?,?,?,?)",id,u.companyId(),r.fechaRecepcion(),r.pesoKg(),required(r.origin(),180),note,u.id());
        event(u,id,"registrado","Lote registrado");return owned(u,id);
    }
    void event(User u,String id,String kind,String detail){db.update("INSERT INTO batch_events(batch_id,actor_id,kind,detail) VALUES(?,?,?,?)",id,u.id(),kind,detail);}
    @GetMapping("/batches/{id}/events") public List<Map<String,Object>> events(@AuthenticationPrincipal User u,@PathVariable String id){owned(u,id);return db.queryForList("SELECT e.kind,e.detail,e.created_at::text AS fecha,a.full_name AS actor FROM batch_events e JOIN app_users a ON a.id=e.actor_id WHERE batch_id=? ORDER BY e.id",id);}
    @GetMapping("/batches/{id}/inspections") public List<Map<String,Object>> inspections(@AuthenticationPrincipal User u,@PathVariable String id){
        owned(u,id);var rows=db.queryForList("SELECT id,filename,final_category AS category,review_note AS note,prediction,created_at::text AS fecha,reviewed_at::text AS \"reviewedAt\" FROM inspections WHERE batch_id=? ORDER BY created_at",id);
        for(var row:rows){try{row.put("prediction",json.readTree((String)row.get("prediction")));}catch(Exception ex){throw new IllegalStateException("Predicción almacenada inválida",ex);}}return rows;
    }
    @PostMapping(value="/batches/{id}/inspections",consumes=MediaType.MULTIPART_FORM_DATA_VALUE) @ResponseStatus(HttpStatus.CREATED) @Transactional
    public Map<String,Object> inspect(@AuthenticationPrincipal User u,@PathVariable String id,@RequestParam("file") MultipartFile file) throws java.io.IOException {
        owned(u,id);String mime=Objects.toString(file.getContentType(),"");
        if(file.isEmpty()||file.getSize()>10*1024*1024||!Set.of("image/jpeg","image/png","image/webp").contains(mime))throw error(HttpStatus.BAD_REQUEST,"Selecciona JPEG, PNG o WEBP de máximo 10 MiB");
        byte[] bytes=file.getBytes();String hash=sha(bytes);
        if(db.queryForObject("SELECT count(*) FROM inspections WHERE batch_id=? AND sha256=?",Integer.class,id,hash)>0)throw error(HttpStatus.CONFLICT,"Esta misma imagen ya fue inspeccionada en el lote");
        var form=new LinkedMultiValueMap<String,Object>();
        var partHeaders=new HttpHeaders();partHeaders.setContentType(MediaType.parseMediaType(mime));
        var resource=new ByteArrayResource(bytes){@Override public String getFilename(){return "fruit."+(mime.equals("image/jpeg")?"jpg":mime.equals("image/png")?"png":"webp");}};
        form.add("file",new HttpEntity<>(resource,partHeaders));
        JsonNode prediction;
        try{prediction=ai.post().uri("/predict").contentType(MediaType.MULTIPART_FORM_DATA).body(form).retrieve().body(JsonNode.class);}catch(RestClientException ex){throw error(HttpStatus.BAD_GATEWAY,"IA no disponible o imagen rechazada; verifica ai-service y vuelve a intentar");}
        if(prediction==null||!prediction.path("detections").isArray())throw error(HttpStatus.BAD_GATEWAY,"Respuesta de IA inválida");
        UUID imageId=UUID.randomUUID();String filename=Objects.toString(file.getOriginalFilename(),"imagen");if(filename.length()>255)filename=filename.substring(0,255);
        db.update("INSERT INTO inspections(id,batch_id,image_bytes,mime,filename,sha256,prediction,created_by) VALUES(?,?,?,?,?,?,?,?)",imageId,id,bytes,mime,filename,hash,prediction.toString(),u.id());
        event(u,id,"inspeccionada","Predicción real almacenada; pendiente de revisión");return Map.of("id",imageId,"prediction",prediction);
    }
    @GetMapping("/batches/{id}/inspections/{imageId}/image") public ResponseEntity<byte[]> image(@AuthenticationPrincipal User u,@PathVariable String id,@PathVariable UUID imageId){
        owned(u,id);var rows=db.queryForList("SELECT image_bytes,mime FROM inspections WHERE id=? AND batch_id=?",imageId,id);if(rows.isEmpty())throw error(HttpStatus.NOT_FOUND,"Imagen no encontrada");var row=rows.getFirst();return ResponseEntity.ok().contentType(MediaType.parseMediaType((String)row.get("mime"))).cacheControl(CacheControl.noStore()).body((byte[])row.get("image_bytes"));
    }
    public record Review(String category,String note){}
    @PatchMapping("/batches/{id}/inspections/{imageId}/review") @Transactional public Map<String,String> review(@AuthenticationPrincipal User u,@PathVariable String id,@PathVariable UUID imageId,@RequestBody Review r){
        role(u,"SUPERVISOR");owned(u,id);if(!CATEGORIES.contains(Objects.toString(r.category(),"")))throw error(HttpStatus.BAD_REQUEST,"Categoría inválida");String note=required(r.note(),1000);
        if(db.update("UPDATE inspections SET final_category=?,review_note=?,reviewed_by=?,reviewed_at=now() WHERE id=? AND batch_id=?",r.category(),note,u.id(),imageId,id)==0)throw error(HttpStatus.NOT_FOUND,"Inspección no encontrada");
        event(u,id,"revisada","Categoría confirmada o corregida por supervisor: "+r.category()+"; "+note);return Map.of("status","REVIEWED");
    }
    @GetMapping("/dashboard") public Map<String,Object> dashboard(@AuthenticationPrincipal User u){packing(u);var totals=db.queryForMap("SELECT count(*) AS lotes,COALESCE(sum(weight_kg),0) AS kg FROM batches WHERE company_id=?",u.companyId());var counts=db.queryForList("SELECT COALESCE(i.final_category,'pendiente') AS category,count(*) AS total FROM inspections i JOIN batches b ON b.id=i.batch_id WHERE b.company_id=? GROUP BY 1 ORDER BY 1",u.companyId());return Map.of("totals",totals,"categories",counts);}
    @RestControllerAdvice public static class Errors {
        @ExceptionHandler(ResponseStatusException.class) public ResponseEntity<Map<String,String>> status(ResponseStatusException e){return ResponseEntity.status(e.getStatusCode()).body(Map.of("message",Objects.toString(e.getReason(),"Error")));}
        @ExceptionHandler(DataIntegrityViolationException.class) public ResponseEntity<Map<String,String>> conflict(){return ResponseEntity.status(409).body(Map.of("message","Registro duplicado o conflicto de datos"));}
    }
}
