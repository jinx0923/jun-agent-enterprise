package com.junstack.admin;
import com.fasterxml.jackson.databind.*;
import java.util.ArrayList;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import com.junstack.admin.license.LicenseService;
@RestController @RequestMapping("/api/admin/sessions")
public class AdminSessionsController {
 public record Summary(String memberId,String memberName,String sessionId,long createdAt,long eventCount){}
 public record Message(long seq,long time,String role,JsonNode content){}
 public record Detail(List<Message> messages,long nextOffset,boolean hasMore){}
 private final JdbcTemplate db;private final AuthService auth;private final ObjectMapper json;private final MemberController members;
 private final LicenseService licenses;
 public AdminSessionsController(JdbcTemplate db,AuthService auth,ObjectMapper json,MemberController members,LicenseService licenses){this.db=db;this.auth=auth;this.json=json;this.members=members;this.licenses=licenses;}
 private AuthService.Actor admin(String token){var a=auth.actor(token);auth.requireReady(a);auth.requireAdmin(a);return a;}
 private JsonNode decode(String value){try{return json.readTree(value);}catch(Exception e){throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Malformed session storage");}}
 private static String normalize(String value,int max){
  if(value==null)return null;
  String trimmed=value.trim();
  if(trimmed.isEmpty())return null;
  if(trimmed.length()>max)throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Search text is too long");
  return trimmed.toLowerCase();
 }
 private static String like(String value){return "%"+value.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%";}
 public List<Summary> list(String token,int offset,int limit){return list(token,offset,limit,null);}
 @GetMapping public List<Summary> list(@RequestHeader(value="Authorization",required=false) String token,@RequestParam(defaultValue="0") int offset,@RequestParam(defaultValue="50") int limit,@RequestParam(required=false) String q){
  var a=admin(token);
  if(!a.consoleOperator()) licenses.requireFeature(a.organizationId(), LicenseService.Feature.SESSION_VIEW);
  if(offset<0||limit<1||limit>100)throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
  String query=normalize(q,128);
  StringBuilder sql=new StringBuilder("select s.member_id,m.display_name,s.server_session_id,s.created_at,s.record_count from member_desktop_body_sessions s join members m on m.id=s.member_id and m.organization_id=s.organization_id left join member_profiles p on p.member_id=m.id where s.organization_id=? and s.deleted_at=0");
  List<Object> args=new ArrayList<>();args.add(a.organizationId());
  if(query!=null){
   sql.append(" and (lower(m.display_name) like ? escape '\\' or lower(m.email) like ? escape '\\' or lower(coalesce(p.username,'')) like ? escape '\\' or exists (select 1 from member_desktop_body_records r where r.organization_id=s.organization_id and r.member_id=s.member_id and r.client_session_id=s.client_session_id and lower(r.body_text) like ? escape '\\'))");
   String pattern=like(query);args.add(pattern);args.add(pattern);args.add(pattern);args.add(pattern);
  }
  sql.append(" order by s.created_at desc,s.server_session_id limit ? offset ?");
  args.add(limit);args.add(offset);
  return db.query(sql.toString(),(rs,n)->new Summary(rs.getString(1),rs.getString(2),rs.getString(3),rs.getLong(4),rs.getLong(5)),args.toArray());
 }
 @GetMapping("/{memberId}/{sessionId}") public Detail detail(@RequestHeader(value="Authorization",required=false) String token,@PathVariable String memberId,@PathVariable String sessionId,@RequestParam(defaultValue="0") long offset){
  var a=admin(token);
  if(!a.consoleOperator()) licenses.requireFeature(a.organizationId(), LicenseService.Feature.SESSION_VIEW);
  if(offset<0)throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
  if(!sessionId.startsWith("desktop-body:"))throw new ResponseStatusException(HttpStatus.NOT_FOUND);
  Long count;List<JsonNode> events;
  {
   var row=db.query("select client_session_id,record_count from member_desktop_body_sessions where organization_id=? and member_id=? and server_session_id=? and deleted_at=0",(rs,n)->new Object[]{rs.getString(1),rs.getLong(2)},a.organizationId(),memberId,sessionId).stream().findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND));
   count=(long)row[1];
   events=db.query("select record_seq,received_at,role,body_text from member_desktop_body_records where organization_id=? and member_id=? and client_session_id=? and record_seq>=? order by record_seq limit 200",(rs,n)->{
    var event=json.createObjectNode();event.put("seq",rs.getLong(1));event.put("time",rs.getLong(2));boolean user="user".equals(rs.getString(3));event.put("type",user?"user/message":"assistant/message");var data=event.putObject("data");var content=user?data.putArray("content"):data.putObject("message").putArray("content");content.addObject().put("type","text").put("text",rs.getString(4));return (JsonNode)event;
   },a.organizationId(),memberId,row[0],offset);
  }
  var messages=events.stream().filter(e->List.of("user/message","assistant/message").contains(e.path("type").asText())).map(e->{var data=e.path("data");var user="user/message".equals(e.path("type").asText());return new Message(e.path("seq").asLong(),e.path("time").asLong(),user?"user":"assistant",user?data.path("content"):data.path("message").path("content"));}).toList();
  long next=events.isEmpty()?offset:events.get(events.size()-1).path("seq").asLong()+1;
  members.audit(a,"session.content.viewed",java.util.UUID.nameUUIDFromBytes((a.organizationId()+":"+memberId+":"+sessionId).getBytes(java.nio.charset.StandardCharsets.UTF_8)).toString());
  return new Detail(messages,next,!events.isEmpty()&&next<count);
 }
}
