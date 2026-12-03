package pe.agroiq;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.*;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import pe.agroiq.SecurityConfig.User;
import static pe.agroiq.BusinessController.*;

@RestController
@RequestMapping("/api")
public class CommerceController {
    private final JdbcTemplate db;
    private static final BigDecimal ZERO=BigDecimal.ZERO, RATE=new BigDecimal("0.04");
    private static final Set<String> CLASSES=Set.of("dm","dp","pl","cp","ox");
    public CommerceController(JdbcTemplate db){this.db=db;}
    @ExceptionHandler(ResponseStatusException.class)
    public ResponseEntity<Map<String,String>> fail(ResponseStatusException e){return ResponseEntity.status(e.getStatusCode()).body(Map.of("message",Objects.toString(e.getReason(),"Operación no permitida")));}
    private Map<String,Object> one(String sql,Object... args){var rows=db.queryForList(sql,args);if(rows.isEmpty())throw error(HttpStatus.NOT_FOUND,"Registro no encontrado");return rows.getFirst();}
    private BigDecimal decimal(Object value){return new BigDecimal(value.toString());}
    private BigDecimal amount(BigDecimal value,int scale,boolean positive){
        if(value==null||value.scale()>scale||value.signum()<0||(positive&&value.signum()==0)||value.compareTo(new BigDecimal("100000000"))>0)throw error(HttpStatus.BAD_REQUEST,"Cantidad o precio inválido");return value;
    }
    private BigDecimal money(BigDecimal x){return x.setScale(2,RoundingMode.HALF_UP);}
    private void event(User u,String id,String kind,String detail){db.update("INSERT INTO batch_events(batch_id,actor_id,kind,detail) VALUES(?,?,?,?)",id,u.id(),kind,detail);}
    private Map<String,Object> batch(User u,String id,boolean lock){packing(u);return one("SELECT * FROM batches WHERE id=? AND company_id=?"+(lock?" FOR UPDATE":""),id,u.companyId());}
    private boolean published(String id){return Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM listings WHERE batch_id=?)",Boolean.class,id));}
    private void defaults(User u){
        // Lock company row so simultaneous first requests cannot overwrite configuration.
        one("SELECT id FROM companies WHERE id=? FOR UPDATE",u.companyId());
        if(Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM destinations WHERE company_id=?)",Boolean.class,u.companyId())))return;
        UUID oil=UUID.randomUUID(),pulp=UUID.randomUUID(),export=UUID.randomUUID();
        db.update("INSERT INTO destinations(id,company_id,name,price) VALUES(?,?,?,?),(?,?,?,?),(?,?,?,?)",oil,u.companyId(),"Aceite de palta",new BigDecimal("1.10"),pulp,u.companyId(),"Pulpa y guacamole",new BigDecimal("1.60"),export,u.companyId(),"Reclasificación",new BigDecimal("4.20"));
        db.update("INSERT INTO destination_rules VALUES(?,?,?),(?,?,?),(?,?,?),(?,?,?)",u.companyId(),"dm",oil,u.companyId(),"dp",oil,u.companyId(),"cp",pulp,u.companyId(),"ox",export);
    }
    @GetMapping("/commerce/catalog") @Transactional
    public Map<String,Object> catalog(@AuthenticationPrincipal User u){packing(u);defaults(u);return Map.of("destinations",db.queryForList("SELECT id,name,price,active FROM destinations WHERE company_id=? ORDER BY name",u.companyId()),"rules",db.queryForList("SELECT category,destination_id AS \"destinationId\" FROM destination_rules WHERE company_id=?",u.companyId()));}
    public record DestinationInput(String name,BigDecimal price,Boolean active){}
    @PostMapping("/commerce/destinations") @Transactional
    public Map<String,Object> createDestination(@AuthenticationPrincipal User u,@RequestBody DestinationInput r){role(u,"SUPERVISOR");defaults(u);UUID id=UUID.randomUUID();String name=required(r.name(),100);if(db.update("INSERT INTO destinations(id,company_id,name,price) VALUES(?,?,?,?) ON CONFLICT(company_id,name) DO NOTHING",id,u.companyId(),name,amount(r.price(),2,false))==0)throw error(HttpStatus.CONFLICT,"Destino existente");return catalog(u);}
    @PutMapping("/commerce/destinations/{id}") @Transactional
    public Map<String,Object> changeDestination(@AuthenticationPrincipal User u,@PathVariable UUID id,@RequestBody DestinationInput r){role(u,"SUPERVISOR");defaults(u);one("SELECT id FROM destinations WHERE id=? AND company_id=?",id,u.companyId());String name=required(r.name(),100);if(Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM destinations WHERE company_id=? AND name=? AND id<>?)",Boolean.class,u.companyId(),name,id)))throw error(HttpStatus.CONFLICT,"Nombre de destino existente");db.update("UPDATE destinations SET name=?,price=?,active=? WHERE id=? AND company_id=?",name,amount(r.price(),2,false),!Boolean.FALSE.equals(r.active()),id,u.companyId());return catalog(u);}
    public record RuleInput(UUID destinationId){}
    @PutMapping("/commerce/rules/{category}") @Transactional
    public Map<String,Object> ruleFor(@AuthenticationPrincipal User u,@PathVariable String category,@RequestBody RuleInput r){role(u,"SUPERVISOR");defaults(u);if(!CLASSES.contains(category))throw error(HttpStatus.BAD_REQUEST,"Categoría inválida");if(r.destinationId()==null)db.update("DELETE FROM destination_rules WHERE company_id=? AND category=?",u.companyId(),category);else{one("SELECT id FROM destinations WHERE company_id=? AND id=? AND active",u.companyId(),r.destinationId());db.update("INSERT INTO destination_rules VALUES(?,?,?) ON CONFLICT(company_id,category) DO UPDATE SET destination_id=EXCLUDED.destination_id",u.companyId(),category,r.destinationId());}return catalog(u);}
    private List<Map<String,Object>> counts(String id){return db.queryForList("SELECT COALESCE(final_category,'pendiente') AS category,count(*) AS total FROM inspections WHERE batch_id=? GROUP BY 1 ORDER BY 1",id);}
    @GetMapping("/batches/{id}/valuation") @Transactional
    public Map<String,Object> valuation(@AuthenticationPrincipal User u,@PathVariable String id){var b=batch(u,id,false);var cat=catalog(u);var vals=db.queryForList("SELECT mode,sample_count AS \"sampleCount\",total_kg AS \"totalKg\",gross,updated_at::text AS \"updatedAt\" FROM valuations WHERE batch_id=?",id);Map<String,Object> result=new LinkedHashMap<>();result.put("weightKg",b.get("weight_kg"));result.put("counts",counts(id));result.put("catalog",cat);result.put("locked",published(id));result.put("valuation",vals.isEmpty()?null:vals.getFirst());result.put("lines",db.queryForList("SELECT id,destination_id AS \"destinationId\",destination_name AS destination,kg,price,value FROM valuation_lines WHERE batch_id=? ORDER BY destination_name",id));return result;}
    public record LineInput(UUID destinationId,BigDecimal kg){}
    public record ValuationInput(String mode,List<LineInput> lines){}
    @PutMapping("/batches/{id}/valuation") @Transactional
    public Map<String,Object> save(@AuthenticationPrincipal User u,@PathVariable String id,@RequestBody ValuationInput r){
        role(u,"SUPERVISOR");var b=batch(u,id,true);if(published(id))throw error(HttpStatus.CONFLICT,"La valorización ya tiene ofertas y no puede modificarse");defaults(u);
        if(!Set.of("REAL","ESTIMATED").contains(Objects.toString(r.mode(),"")))throw error(HttpStatus.BAD_REQUEST,"Modalidad inválida");
        var counts=counts(id);int sample=counts.stream().filter(x->!"pendiente".equals(x.get("category"))).mapToInt(x->((Number)x.get("total")).intValue()).sum();
        BigDecimal weight=decimal(b.get("weight_kg"));Map<UUID,BigDecimal> quantities=new LinkedHashMap<>();
        if("ESTIMATED".equals(r.mode())){
            if(sample==0||counts.stream().anyMatch(x->"pendiente".equals(x.get("category"))))throw error(HttpStatus.BAD_REQUEST,"Para estimar, revisa todas las fotografías y registra al menos una inspección");
            var mapped=db.queryForList("SELECT r.category,r.destination_id FROM destination_rules r JOIN destinations d ON d.id=r.destination_id AND d.company_id=r.company_id WHERE r.company_id=? AND d.active",u.companyId());
            Map<UUID,Integer> grouped=new LinkedHashMap<>();for(var c:counts)for(var m:mapped)if(c.get("category").equals(m.get("category")))grouped.merge((UUID)m.get("destination_id"),((Number)c.get("total")).intValue(),Integer::sum);
            grouped.forEach((dest,n)->{BigDecimal kg=weight.multiply(BigDecimal.valueOf(n)).divide(BigDecimal.valueOf(sample),3,RoundingMode.DOWN);if(kg.signum()>0)quantities.put(dest,kg);});
        }else{
            if(r.lines()==null||r.lines().size()>100)throw error(HttpStatus.BAD_REQUEST,"Distribución inválida");
            for(var l:r.lines()){if(l==null||l.destinationId()==null)throw error(HttpStatus.BAD_REQUEST,"Destino requerido");BigDecimal kg=amount(l.kg(),3,false);if(kg.signum()>0&&quantities.putIfAbsent(l.destinationId(),kg)!=null)throw error(HttpStatus.BAD_REQUEST,"Destino duplicado");}
        }
        BigDecimal total=quantities.values().stream().reduce(ZERO,BigDecimal::add);if(total.signum()<=0||total.compareTo(weight)>0)throw error(HttpStatus.BAD_REQUEST,"El peso distribuido debe ser positivo y no superar el peso del lote");
        db.update("INSERT INTO valuations(batch_id,mode,sample_count,total_kg,gross,created_by) VALUES(?,?,?,?,0,?) ON CONFLICT(batch_id) DO UPDATE SET mode=EXCLUDED.mode,sample_count=EXCLUDED.sample_count,total_kg=EXCLUDED.total_kg,gross=0,created_by=EXCLUDED.created_by,updated_at=now()",id,r.mode(),sample,total,u.id());
        db.update("DELETE FROM valuation_lines WHERE batch_id=?",id);BigDecimal gross=ZERO;
        for(var q:quantities.entrySet()){var d=one("SELECT name,price FROM destinations WHERE id=? AND company_id=? AND active",q.getKey(),u.companyId());BigDecimal price=decimal(d.get("price")),value=money(q.getValue().multiply(price));gross=gross.add(value);db.update("INSERT INTO valuation_lines VALUES(?,?,?,?,?,?,?)",UUID.randomUUID(),id,q.getKey(),d.get("name"),q.getValue(),price,value);}
        db.update("UPDATE valuations SET gross=? WHERE batch_id=?",gross,id);event(u,id,"valorizado",r.mode()+" · "+total+" kg · S/ "+gross);return valuation(u,id);
    }
    private static final String OFFERS="""
        SELECT l.id,l.batch_id AS "batchId",l.line_id AS "lineId",l.company_id AS "sellerId",c.name AS seller,
        l.destination_name AS destination,l.kg,l.price,l.pickup_date AS "pickupDate",l.notes,
        COALESCE(s.reserved,0) AS reserved,COALESCE(s.sold,0) AS sold,
        l.kg-COALESCE(s.reserved,0)-COALESCE(s.sold,0) AS available
        FROM listings l JOIN companies c ON c.id=l.company_id
        LEFT JOIN LATERAL (SELECT sum(kg) FILTER (WHERE status='ACCEPTED') AS reserved,sum(kg) FILTER (WHERE status='COMPLETED') AS sold FROM purchase_orders WHERE listing_id=l.id) s ON true
        """;
    @GetMapping("/batches/{id}/listings") public List<Map<String,Object>> batchListings(@AuthenticationPrincipal User u,@PathVariable String id){batch(u,id,false);return db.queryForList(OFFERS+" WHERE l.batch_id=? ORDER BY l.created_at DESC",id);}
    public record PublishInput(UUID lineId,BigDecimal price,LocalDate pickupDate,String notes,boolean eligible){}
    @PostMapping("/batches/{id}/listings") @Transactional
    public Map<String,Object> publish(@AuthenticationPrincipal User u,@PathVariable String id,@RequestBody PublishInput r){
        role(u,"SUPERVISOR");batch(u,id,true);var line=one("SELECT vl.*,v.mode FROM valuation_lines vl JOIN valuations v ON v.batch_id=vl.batch_id WHERE vl.id=? AND vl.batch_id=?",r.lineId(),id);
        if(!"REAL".equals(line.get("mode"))||!r.eligible())throw error(HttpStatus.BAD_REQUEST,"Confirma peso real y aptitud para el destino; no se publican estimaciones");
        if(r.pickupDate()==null||r.pickupDate().isBefore(LocalDate.now(java.time.ZoneId.of("America/Lima"))))throw error(HttpStatus.BAD_REQUEST,"Fecha de retiro inválida");String notes=Objects.toString(r.notes(),"");if(notes.length()>1000)throw error(HttpStatus.BAD_REQUEST,"Observación demasiado larga");
        UUID listing=UUID.randomUUID();if(db.update("INSERT INTO listings(id,line_id,batch_id,company_id,destination_name,kg,price,pickup_date,notes) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(line_id) DO NOTHING",listing,r.lineId(),id,u.companyId(),line.get("destination_name"),line.get("kg"),amount(r.price(),2,true),r.pickupDate(),notes)==0)throw error(HttpStatus.CONFLICT,"Fracción ya publicada");
        event(u,id,"publicado","Oferta: "+line.get("destination_name")+" · "+line.get("kg")+" kg; peso real y aptitud declarados por supervisor");return one(OFFERS+" WHERE l.id=?",listing);
    }
    @GetMapping("/listings") public List<Map<String,Object>> listings(@AuthenticationPrincipal User u){role(u,"COMPRADOR","SUPERVISOR");return "COMPRADOR".equals(u.role())?db.queryForList(OFFERS+" WHERE l.pickup_date>= (now() AT TIME ZONE 'America/Lima')::date AND l.kg>COALESCE(s.reserved,0)+COALESCE(s.sold,0) ORDER BY l.created_at DESC"):db.queryForList(OFFERS+" WHERE l.company_id=? ORDER BY l.created_at DESC",u.companyId());}
    @GetMapping("/listings/{id}") public Map<String,Object> listing(@AuthenticationPrincipal User u,@PathVariable UUID id){role(u,"COMPRADOR","SUPERVISOR");return "COMPRADOR".equals(u.role())?one(OFFERS+" WHERE l.id=?",id):one(OFFERS+" WHERE l.id=? AND l.company_id=?",id,u.companyId());}
    private static final String ORDERS="""
        SELECT o.id,o.listing_id AS "listingId",l.batch_id AS "batchId",l.destination_name AS destination,
        c.name AS seller,b.name AS buyer,o.kg,o.price,o.gross,o.commission,o.gross-o.commission AS net,o.status,o.created_at::text AS "createdAt"
        FROM purchase_orders o JOIN listings l ON l.id=o.listing_id JOIN companies c ON c.id=l.company_id JOIN companies b ON b.id=o.buyer_company_id
        """;
    @GetMapping("/orders") public List<Map<String,Object>> orders(@AuthenticationPrincipal User u){role(u,"COMPRADOR","SUPERVISOR");return db.queryForList(ORDERS+("COMPRADOR".equals(u.role())?" WHERE o.buyer_company_id=?":" WHERE l.company_id=?")+" ORDER BY o.created_at DESC",u.companyId());}
    public record OrderInput(UUID listingId,BigDecimal kg){}
    @PostMapping("/orders") @Transactional
    public Map<String,Object> order(@AuthenticationPrincipal User u,@RequestBody OrderInput r){
        role(u,"COMPRADOR");one("SELECT id FROM listings WHERE id=? FOR UPDATE",r.listingId());var offer=one(OFFERS+" WHERE l.id=? AND l.pickup_date >= (now() AT TIME ZONE 'America/Lima')::date",r.listingId());BigDecimal kg=amount(r.kg(),3,true);if(kg.compareTo(decimal(offer.get("available")))>0)throw error(HttpStatus.CONFLICT,"Stock insuficiente");BigDecimal price=decimal(offer.get("price")),gross=money(kg.multiply(price));UUID id=UUID.randomUUID();db.update("INSERT INTO purchase_orders(id,listing_id,buyer_company_id,created_by,kg,price,gross,commission,status) VALUES(?,?,?,?,?,?,?,?,'PENDING')",id,r.listingId(),u.companyId(),u.id(),kg,price,gross,money(gross.multiply(RATE)));return one(ORDERS+" WHERE o.id=?",id);
    }
    @PostMapping("/orders/{id}/{action}") @Transactional
    public Map<String,Object> transition(@AuthenticationPrincipal User u,@PathVariable UUID id,@PathVariable String action){
        role(u,"COMPRADOR","SUPERVISOR");boolean buyer="COMPRADOR".equals(u.role());
        if(buyer&&!"cancel".equals(action))throw error(HttpStatus.FORBIDDEN,"Solo el supervisor vendedor puede gestionar la entrega");
        String ownership=buyer?"o.buyer_company_id=?":"l.company_id=?";
        var initial=one("SELECT o.listing_id FROM purchase_orders o JOIN listings l ON l.id=o.listing_id WHERE o.id=? AND "+ownership,id,u.companyId());UUID listing=(UUID)initial.get("listing_id");
        one("SELECT id FROM listings WHERE id=? FOR UPDATE",listing);var o=one("SELECT o.* FROM purchase_orders o JOIN listings l ON l.id=o.listing_id WHERE o.id=? AND "+ownership+" FOR UPDATE OF o",id,u.companyId());String status=(String)o.get("status");String next;
        switch(action){case "accept"->{if(buyer||!"PENDING".equals(status))throw error(HttpStatus.CONFLICT,"No se puede aceptar este pedido");var offer=one(OFFERS+" WHERE l.id=?",listing);if(decimal(o.get("kg")).compareTo(decimal(offer.get("available")))>0)throw error(HttpStatus.CONFLICT,"Stock insuficiente: rechaza o solicita otra cantidad");if(LocalDate.parse(offer.get("pickupDate").toString()).isBefore(LocalDate.now(java.time.ZoneId.of("America/Lima"))))throw error(HttpStatus.CONFLICT,"Fecha de retiro vencida");next="ACCEPTED";}
            case "reject"->{if(buyer||!"PENDING".equals(status))throw error(HttpStatus.CONFLICT,"No se puede rechazar");next="REJECTED";}
            case "cancel"->{if(!(buyer?"PENDING".equals(status):"ACCEPTED".equals(status)))throw error(HttpStatus.CONFLICT,"No se puede cancelar");next="CANCELLED";}
            case "complete"->{if(buyer||!"ACCEPTED".equals(status))throw error(HttpStatus.CONFLICT,"No se puede completar");next="COMPLETED";}
            default->throw error(HttpStatus.BAD_REQUEST,"Acción inválida");}
        db.update("UPDATE purchase_orders SET status=?,updated_at=now() WHERE id=?",next,id);if(!buyer){var l=one("SELECT batch_id FROM listings WHERE id=?",listing);event(u,(String)l.get("batch_id"),"pedido_"+next.toLowerCase(Locale.ROOT),"Pedido "+id+" · "+o.get("kg")+" kg");}return one(ORDERS+" WHERE o.id=?",id);
    }
}
