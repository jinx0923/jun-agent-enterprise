<script setup>
import {computed,onMounted,reactive,ref} from 'vue'
import {Drawer,Message,Modal} from '@arco-design/web-vue'
import {IconApps,IconUserGroup,IconSafe,IconRobot,IconIdcard,IconHistory,IconFolder,IconMindMapping,IconSearch,IconPlus,IconDown,IconMore,IconRefresh,IconExport,IconUser} from '@arco-design/web-vue/es/icon'
import {api,post,patch} from './api'
const me=ref(null),page=ref('members'),busy=ref(false),error=ref(''),members=ref([]),audits=ref([]),sessions=ref([]),sessionOffset=ref(0),sessionDetail=ref(null),sessionMessages=ref([]),sessionMore=ref(false),sessionNext=ref(0),sessionSearch=ref('')
const providerConfig=reactive({revision:0,providers:[]});
const gateway=reactive({hasAccessKey:false}),gatewayKey=ref('');
const collapsedProviders=reactive({});
function isProviderCollapsed(id){return !!collapsedProviders[id]}
function toggleProvider(id){collapsedProviders[id]=!collapsedProviders[id]}
function removeProvider(index){const id=providerConfig.providers[index]?.id;providerConfig.providers.splice(index,1);if(id)delete collapsedProviders[id]}
function addProvider(){const id='provider-'+Date.now();providerConfig.providers.push({id,displayName:'',baseUrl:'',protocol:'openai-completions',enabled:false,hasKey:false,apiKey:'',models:[]});collapsedProviders[id]=false}
function addModel(provider){provider.models.push({id:'',displayName:'',contextWindow:null,maxOutputTokens:null,images:false})}
async function loadModels(){Object.keys(revealedKeys).forEach(k=>delete revealedKeys[k]);try{Object.assign(providerConfig,await run(()=>api('/admin/model-providers')));providerConfig.providers.forEach(p=>{p.apiKey='';if(!(p.id in collapsedProviders))collapsedProviders[p.id]=true});Object.assign(gateway,await api('/admin/model-gateway'));gatewayKey.value=''}catch{}}
async function saveModels(){Object.keys(revealedKeys).forEach(k=>delete revealedKeys[k]);saving.value=true;try{if(!gateway.hasAccessKey&&!gatewayKey.value){Message.error('请设置至少 32 位的内部访问 Key');return;}Object.assign(providerConfig,await run(()=>api('/admin/model-providers',{method:'PUT',body:JSON.stringify({expectedRevision:providerConfig.revision,providers:providerConfig.providers,accessKey:gatewayKey.value})})));providerConfig.providers.forEach(p=>p.apiKey='');gatewayKey.value='';Object.assign(gateway,await api('/admin/model-gateway'));Message.success('接口和成员访问配置已保存')}catch{}finally{saving.value=false}}
const revealedKeys=reactive({});
async function revealKey(provider){const id=provider?.id||'__internal';if(revealedKeys[id]){delete revealedKeys[id];return;}try{const result=await run(()=>api(provider?'/admin/model-providers/'+encodeURIComponent(provider.id)+'/reveal-key':'/admin/model-gateway/reveal-key',{method:'POST'}));revealedKeys[id]=result.key}catch{}}
const loginForm=reactive({email:'',password:''}),passwordForm=reactive({currentPassword:'',newPassword:''})
const showPassword=ref(false),rememberPassword=ref(true)
const LOGIN_MEMORY_KEY='junstack-admin-login-memory'
function loadRememberedLogin(){
  try{
    const raw=localStorage.getItem(LOGIN_MEMORY_KEY)
    if(!raw)return
    const saved=JSON.parse(raw)
    if(saved?.email)loginForm.email=saved.email
    if(saved?.password)loginForm.password=saved.password
    rememberPassword.value=true
  }catch{}
}
function persistRememberedLogin(){
  if(!rememberPassword.value){localStorage.removeItem(LOGIN_MEMORY_KEY);return}
  localStorage.setItem(LOGIN_MEMORY_KEY,JSON.stringify({email:loginForm.email,password:loginForm.password}))
}
function forgotPassword(){Message.info('请联系管理员重置密码')}
const organization=ref({name:'junstack',departments:[],profiles:[],policy:{directoryScope:'ORGANIZATION',sharingEnabled:true,revision:0}})
const department=ref('all'),search=ref(''),statusFilter=ref('all'),recursive=ref(true),selected=ref([])
const drawer=ref(false),editing=ref(null),saving=ref(false),secret=ref(''),deptModal=ref(false),deptEditing=ref(null)
const memberFormInModal=ref(true)
const orgNameModal=ref(false),orgNameForm=reactive({name:''})
const form=reactive({displayName:'',email:'',role:'MEMBER',departmentId:'',username:'',employeeNumber:'',jobTitle:''})
const deptForm=reactive({name:'',parentId:'',expectedRevision:0})
const policy=reactive({directoryScope:'ORGANIZATION',sharingEnabled:true,revision:0})
const owner=computed(()=>me.value?.role==='OWNER'),admin=computed(()=>['OWNER','ADMIN'].includes(me.value?.role))
const title=computed(()=>({overview:'总览',members:'成员与部门',roles:'角色权限',visibility:'通讯录范围',audit:'操作记录',sessions:'会话查阅',settings:'企业信息',models:'模型服务'})[page.value])
const profile=id=>organization.value.profiles.find(p=>p.memberId===id)||{}
const roleLabel=r=>({OWNER:'所有者',ADMIN:'管理员',MEMBER:'成员'})[r]||r
const departmentName=id=>organization.value.departments.find(d=>d.id===id)?.name||'未分配部门'
const deptOptions=computed(()=>organization.value.departments.map(d=>({value:d.id,label:d.name})))
function tree(parent=null){return organization.value.departments.filter(d=>(d.parentId||null)===parent).map(d=>({key:d.id,title:d.name,children:tree(d.id)}))}
const treeData=computed(()=>[{key:'all',title:organization.value.name,children:[...tree(),{key:'unassigned',title:'未分配部门'}]}])
function descendants(id){return [id,...organization.value.departments.filter(d=>d.parentId===id).flatMap(d=>descendants(d.id))]}
const filtered=computed(()=>members.value.filter(m=>{const p=profile(m.id),q=search.value.trim().toLowerCase();return (!q||[m.displayName,m.email,p.username,p.employeeNumber].some(v=>v?.toLowerCase().includes(q)))&&(statusFilter.value==='all'||m.active===(statusFilter.value==='active'))&&(department.value==='all'||(department.value==='unassigned'?!p.departmentId:(recursive.value?descendants(department.value).includes(p.departmentId):p.departmentId===department.value)))}))
const currentDepartment=computed(()=>organization.value.departments.find(d=>d.id===department.value))
const canEdit=m=>m.role!=='OWNER'&&(owner.value||m.role==='MEMBER')
async function run(fn){error.value='';try{return await fn()}catch(e){error.value=e.message;Message.error(e.message);throw e}}
async function load(){if(!me.value||me.value.mustChangePassword)return;if(!admin.value)return;const [m,o,a]=await Promise.all([api('/admin/members'),api('/admin/organization'),api('/admin/audit')]);members.value=m;organization.value=o;audits.value=a;Object.assign(policy,o.policy)}
async function login(){busy.value=true;try{await run(async()=>{me.value=await post('/auth/browser-login',loginForm);persistRememberedLogin();if(!rememberPassword.value)loginForm.password='';await load()})}catch{}finally{busy.value=false}}
async function logout(){try{await post('/auth/logout',{});me.value=null;members.value=[];selected.value=[];sessions.value=[];sessionDetail.value=null;sessionMessages.value=[]}catch(e){Message.error(e.message)}}
async function changePassword(){try{await run(()=>post('/auth/change-password',passwordForm));me.value=null;Object.assign(passwordForm,{currentPassword:'',newPassword:''});Message.success('密码已设置，请重新登录')}catch{}}
async function refresh(){try{await run(load);if(page.value==='models')await loadModels();if(page.value==='sessions')await loadSessions()}catch{}}
const license = ref(null)
const licenseStatusText = computed(() => {
  const item = license.value
  if (!item) return '—'
  const until = item.notAfter ? new Date(item.notAfter).toLocaleDateString() : ''
  if (item.status === 'pending') {
    const start = item.notBefore ? new Date(item.notBefore).toLocaleDateString() : ''
    return start ? `将于${start}生效` : '尚未生效'
  }
  if (item.status === 'expiring') return `将于${until}到期`
  if (item.status === 'active') return `有效至${until}`
  return { none: '未授权', invalid: '授权无效', expired: '已过期' }[item.status] || item.status
})
function featureText(name) {
  return license.value?.features?.[name] ? '开' : '关'
}
async function loadLicense() {
  license.value = await run(() => api('/admin/license'))
}
async function copyInstallation() {
  if (!license.value?.installationId) return
  await navigator.clipboard.writeText(license.value.installationId)
  Message.success('已复制安装标识')
}
async function uploadLicense(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  let body
  try {
    body = JSON.parse(await file.text())
  } catch {
    Message.error('许可证格式无效')
    return
  }
  try {
    license.value = await run(() => api('/admin/license', { method: 'PUT', body: JSON.stringify(body) }))
    Message.success('企业授权已更新')
  } catch {}
}
function navigate(key){page.value=key;selected.value=[];sessionDetail.value=null;if(key==='models')loadModels();if(key==='sessions'){sessionOffset.value=0;loadSessions()};if(key==='settings')loadLicense()}
function sessionQuery(){const q=new URLSearchParams({offset:String(sessionOffset.value)});const text=sessionSearch.value.trim();if(text)q.set('q',text);return q.toString()}
async function loadSessions(){try{sessions.value=await run(()=>api('/admin/sessions?'+sessionQuery()))}catch{}}
function searchSessions(){sessionOffset.value=0;sessionDetail.value=null;sessionMessages.value=[];loadSessions()}
function resetSessionSearch(){sessionSearch.value='';searchSessions()}
async function viewSession(record,more=false){try{const result=await run(()=>api('/admin/sessions/'+encodeURIComponent(record.memberId)+'/'+encodeURIComponent(record.sessionId)+'?offset='+(more?sessionNext.value:0)));sessionDetail.value=record;sessionMessages.value=more?[...sessionMessages.value,...result.messages]:result.messages;sessionNext.value=result.nextOffset;sessionMore.value=result.hasMore}catch{}}
function messageText(content){if(typeof content==='string')return content;if(Array.isArray(content))return content.map(part=>part.type==='text'?part.text:part.type==='image'?'[图片]':part.type==='file'?'[附件]':'').filter(Boolean).join('\n');return ''}
function escapeHtml(text){return String(text).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
function escapeRegExp(text){return String(text).replace(/[.*+?^${}()|[\]\\]/g,'\\$&')}
function highlightMessageText(content){
  const text=messageText(content)
  if(!text)return escapeHtml('[非文本内容]')
  const q=sessionSearch.value.trim()
  if(!q)return escapeHtml(text)
  const re=new RegExp(escapeRegExp(q),'gi')
  let out='',last=0,match
  while((match=re.exec(text))!==null){
    out+=escapeHtml(text.slice(last,match.index))
    out+=`<mark class="session-hit">${escapeHtml(match[0])}</mark>`
    last=match.index+match[0].length
    if(match[0].length===0){re.lastIndex+=1;if(re.lastIndex>text.length)break}
  }
  return out+escapeHtml(text.slice(last))
}
function openMember(m=null){memberFormInModal.value=!m;editing.value=m;Object.assign(form,{displayName:m?.displayName||'',email:m?.email||'',role:m?.role||'MEMBER',departmentId:profile(m?.id).departmentId||(department.value!=='all'&&department.value!=='unassigned'?department.value:''),username:profile(m?.id).username||'',employeeNumber:profile(m?.id).employeeNumber||'',jobTitle:profile(m?.id).jobTitle||''});drawer.value=true}
async function saveMember(){if(!form.displayName.trim()||!form.email.trim())return Message.warning('请填写姓名和邮箱');if(form.username&&(!/^[a-z0-9_.-]{2,64}$/i.test(form.username)||['a','b','admin'].includes(form.username.toLowerCase())))return Message.warning('登录用户名为 2–64 位字母、数字、点、下划线或短横线');saving.value=true;try{await run(async()=>{let m=editing.value;if(!m){const result=await post('/admin/members',{email:form.email,displayName:form.displayName,role:form.role});m=result.member;editing.value=m;secret.value=result.temporaryPassword}else if(m.role!==form.role){m=await patch(`/admin/members/${m.id}`,{role:form.role,expectedRevision:m.revision});editing.value=m}await api(`/admin/organization/profiles/${m.id}`,{method:'PUT',body:JSON.stringify({...form,expectedRevision:m.revision})});drawer.value=false;await load();Message.success('成员资料已保存')})}catch{}finally{saving.value=false}}
async function toggle(m){Modal.confirm({title:m.active?'停用成员':'启用成员',content:m.active?'停用后，成员登录和 DSH 实例凭据立即失效。重新启用后需重新配置实例凭据。':'允许该成员重新登录。',onOk:async()=>{await run(()=>patch(`/admin/members/${m.id}`,{active:!m.active,expectedRevision:m.revision}));await load()}})}
async function batch(active){const targets=members.value.filter(m=>selected.value.includes(m.id));if(targets.some(m=>!canEdit(m)))return Message.warning('所选包含无权管理的成员');Modal.confirm({title:`批量${active?'启用':'停用'} ${targets.length} 位成员`,content:active?'允许成员重新登录。':'登录会话和实例凭据将失效。',onOk:async()=>{for(const m of targets)await run(()=>patch(`/admin/members/${m.id}`,{active,expectedRevision:m.revision}));selected.value=[];await load()}})}
const moveModal=ref(false),moveDepartment=ref('')
async function moveMembers(){try{await run(async()=>{for(const m of members.value.filter(x=>selected.value.includes(x.id))){if(!canEdit(m))throw Error('无权调整此成员');await api(`/admin/organization/profiles/${m.id}`,{method:'PUT',body:JSON.stringify({...profile(m.id),displayName:m.displayName,departmentId:moveDepartment.value,expectedRevision:m.revision})})}moveModal.value=false;selected.value=[];await load();Message.success('部门已调整')})}catch{}}
function openDepartment(d=null,parent=''){deptEditing.value=d;Object.assign(deptForm,{name:d?.name||'',parentId:d?.parentId||parent,expectedRevision:d?.revision||0});deptModal.value=true}
async function saveDepartment(){try{await run(async()=>{if(deptEditing.value)await patch(`/admin/organization/departments/${deptEditing.value.id}`,deptForm);else await post('/admin/organization/departments',deptForm);deptModal.value=false;await load();Message.success('部门已保存')})}catch{}}
function deleteDepartment(){if(!currentDepartment.value)return;const d=currentDepartment.value;Modal.confirm({title:`删除部门“${d.name}”`,content:'只有没有成员和子部门的空部门可以删除。',onOk:async()=>{await run(()=>api(`/admin/organization/departments/${d.id}`,{method:'DELETE'}));department.value='all';await load()}})}
async function savePolicy(){try{await run(async()=>{Object.assign(policy,await api('/admin/organization/policy',{method:'PUT',body:JSON.stringify(policy)}));Message.success('权限策略已保存，DSH 同事目录与新分享即时生效');await load()})}catch{}}
function openOrgName(){orgNameForm.name=organization.value.name||'';orgNameModal.value=true}
async function saveOrgName(){const name=orgNameForm.name.trim();if(!name){Message.warning('请填写企业名称');return false}try{await run(async()=>{const result=await patch('/admin/organization',{name});organization.value={...organization.value,name:result.name};orgNameModal.value=false;Message.success('企业名称已更新')});return true}catch{return false}}
const permissionRows=[{action:'维护部门与普通成员',owner:'允许',admin:'允许',member:'不允许'},{action:'任命、变更管理员',owner:'允许',admin:'不允许',member:'不允许'},{action:'修改企业名称',owner:'允许',admin:'不允许',member:'不允许'},{action:'修改通讯录与分享策略',owner:'允许',admin:'不允许',member:'不允许'},{action:'查看操作记录',owner:'允许',admin:'允许',member:'不允许'},{action:'查找同事与分享资料',owner:'按组织策略',admin:'按组织策略',member:'按组织策略'},{action:'只读查阅本组织会话（记入操作记录）',owner:'允许',admin:'允许',member:'不允许'},{action:'读取协作分享内容',owner:'仅参与双方',admin:'仅参与双方',member:'仅参与双方'}]
const auditLabel=x=>({'session.content.viewed':'查看会话正文','member.created':'添加成员','member.updated':'更新成员权限','member.disabled':'停用成员','member.profile.updated':'更新成员资料','department.created':'创建部门','department.updated':'编辑部门','department.deleted':'删除部门','organization.renamed':'修改企业名称','organization.policy.updated':'更新组织策略','runtime.credential.revoked':'撤销实例凭据','license.uploaded':'更新企业授权'})[x]||x
onMounted(()=>{
  loadRememberedLogin()
  api('/auth/me').then(async account=>{me.value=account;await load()}).catch(()=>{me.value=null})
})
</script>

<template>
<main v-if="!me||me.mustChangePassword" class="login-page">
  <header class="login-header">
    <img class="login-brand-logo" src="/junstack-brand.png?v=4" alt="JunStack 钧智科技"/>
  </header>
  <div class="login-content">
    <section class="login-promotion" aria-labelledby="login-promotion-title">
      <div class="login-promotion-copy">
        <p class="login-eyebrow">与均智一起</p>
        <h2 id="login-promotion-title" class="login-promotion-title">更现代，更产品，更一目了然</h2>
        <p class="login-promotion-desc">以场景为中心，卡片、图表、列表多维度组合；面向更广泛的用户，管理者、开发者、业务用户全面一体。</p>
      </div>
    </section>
    <section class="login-section" aria-labelledby="login-page-title">
      <div class="login-box">
        <div class="login-intro">
          <h1 id="login-page-title" class="login-title">{{me?'设置登录密码':'登录控制台'}}</h1>
          <p class="login-subtitle">{{me?'请设置至少 12 位的新密码后继续':'开始您的均智之旅'}}</p>
        </div>
        <form class="login-form" autocomplete="on" novalidate @submit.prevent="me?changePassword():login()">
          <template v-if="!me">
            <div class="login-field" :class="{'is-invalid':!!error}">
              <label for="login-account">账号</label>
              <div class="login-control">
                <input id="login-account" v-model="loginForm.email" type="text" maxlength="64" autocomplete="username" spellcheck="false" placeholder="请输入账号" @input="error=''"/>
              </div>
            </div>
            <div class="login-field login-password-item" :class="{'is-invalid':!!error}">
              <label for="login-password">密码</label>
              <div class="login-control has-action">
                <input id="login-password" v-model="loginForm.password" :type="showPassword?'text':'password'" maxlength="256" autocomplete="current-password" placeholder="请输入密码" @input="error=''"/>
                <button class="login-reveal" type="button" :aria-label="showPassword?'隐藏密码':'显示密码'" :aria-pressed="showPassword" @click="showPassword=!showPassword">
                  <svg width="22" height="22" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                    <path d="M2 10s2.9-5 8-5 8 5 8 5-2.9 5-8 5-8-5-8-5Z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/>
                    <circle cx="10" cy="10" r="2.3" stroke="currentColor" stroke-width="1.4"/>
                    <path v-if="showPassword" d="M4 16 16 4" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
                  </svg>
                </button>
              </div>
            </div>
            <div class="login-extras">
              <label class="login-remember">
                <input v-model="rememberPassword" type="checkbox"/>
                <span>记住密码</span>
              </label>
              <button class="login-forgot" type="button" @click="forgotPassword">忘记密码</button>
            </div>
          </template>
          <template v-else>
            <div class="login-field" :class="{'is-invalid':!!error}">
              <label for="login-temp">临时密码</label>
              <div class="login-control">
                <input id="login-temp" v-model="passwordForm.currentPassword" type="password" autocomplete="current-password"/>
              </div>
            </div>
            <div class="login-field" :class="{'is-invalid':!!error}">
              <label for="login-new">新密码（至少 12 位）</label>
              <div class="login-control">
                <input id="login-new" v-model="passwordForm.newPassword" type="password" autocomplete="new-password"/>
              </div>
            </div>
          </template>
          <div v-if="error" class="login-alert is-on" role="alert">
            <svg width="15" height="15" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.4"/>
              <path d="M8 4.6v4.2M8 11.4v.2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
            </svg>
            <span>{{error}}</span>
          </div>
          <button class="login-submit" type="submit" :disabled="busy">{{busy?(me?'保存中…':'登录中…'):(me?'设置密码':'立即登录')}}</button>
        </form>
      </div>
    </section>
  </div>
</main>
<div v-else class="console">
<aside class="sidebar">
  <div class="sidebar-brand"><img class="sidebar-brand-logo" src="/junstack-brand.png?v=4" alt="JunStack 钧智科技"/></div>
  <a-dropdown @select="logout">
    <button class="account-menu" type="button" aria-label="账号菜单">
      <a-avatar :size="40" shape="square">{{me.displayName.slice(0,1)}}</a-avatar>
      <span class="account-label"><small>{{me.organizationName || organization.name}}</small><strong>{{me.displayName}}</strong></span>
      <icon-more class="account-more"/>
    </button>
    <template #content><a-doption value="logout">退出登录</a-doption></template>
  </a-dropdown>
  <div class="sidebar-menu-region">
    <a-menu :selected-keys="[page]" :default-open-keys="['organization','security']" @menu-item-click="navigate">
      <a-menu-item key="overview"><template #icon><icon-apps/></template>总览</a-menu-item>
      <a-sub-menu v-if="admin" key="organization"><template #icon><icon-user-group/></template><template #title>组织</template><a-menu-item key="members">成员与部门</a-menu-item><a-menu-item key="roles">角色权限</a-menu-item><a-menu-item key="visibility">通讯录范围</a-menu-item></a-sub-menu>
      <a-sub-menu v-if="admin" key="security"><template #icon><icon-safe/></template><template #title>审计</template><a-menu-item key="audit">操作记录</a-menu-item><a-menu-item key="sessions">会话查阅</a-menu-item></a-sub-menu>
      <a-menu-item v-if="admin" key="models"><template #icon><icon-robot/></template>模型服务</a-menu-item>
      <a-menu-item v-if="admin" key="settings"><template #icon><icon-idcard/></template>企业信息</a-menu-item>
    </a-menu>
  </div>
</aside>
<div class="console-main">
<header class="header">
  <h1 class="header-title">{{title}}</h1>
  <div class="page-toolbar">
    <a-button @click="refresh"><template #icon><icon-refresh/></template>刷新</a-button>
    <a-button v-if="admin && page==='members'" type="primary" @click="openMember()"><template #icon><icon-plus/></template>添加成员</a-button>
  </div>
</header>
<main class="workspace">
<a-alert v-if="!admin" type="info">你是普通成员，无权访问组织管理。请在 DSH 中使用企业协作。<a-button style="margin-left:16px" @click="openDsh">打开我的 DSH</a-button></a-alert>
<template v-else-if="page==='members'">
<section class="organization-layout"><aside class="department-pane"><div class="pane-title"><strong>部门</strong><a-button type="text" size="small" @click="openDepartment()"><template #icon><icon-plus/></template>添加</a-button></div><div class="department-tree"><a-tree :data="treeData" :selected-keys="[department]" :default-expand-all="true" block-node @select="keys=>{department=keys[0]||'all';selected=[]}"><template #icon><icon-folder/></template></a-tree></div><div v-if="currentDepartment" class="department-actions"><a-button size="small" @click="openDepartment(null,currentDepartment.id)">添加子部门</a-button><a-button size="small" @click="openDepartment(currentDepartment)">编辑</a-button><a-button size="small" status="danger" @click="deleteDepartment">删除</a-button></div><p class="department-footnote">{{organization.departments.length}} 个部门 · 最多 10 层</p></aside>
<div class="member-pane">
  <div class="member-heading">
    <span class="stat-icon stat-icon-members" aria-hidden="true"><icon-user-group/></span>
    <div class="member-scope">
      <h2>{{department==='all'?organization.name:department==='unassigned'?'未分配部门':currentDepartment?.name}}</h2>
      <span v-if="selected.length" class="selection-count">已选 {{selected.length}} 人</span>
    </div>
    <div class="member-total"><strong>{{filtered.length}}</strong><span>名成员</span></div>
  </div>
  <div class="table-panel">
    <div class="table-toolbar">
      <div class="toolbar-filters"><a-input-search v-model="search" placeholder="搜索人员 / 登录用户名" allow-clear/><a-select v-model="statusFilter" style="width:116px"><a-option value="all">全部状态</a-option><a-option value="active">已启用</a-option><a-option value="disabled">已停用</a-option></a-select><a-checkbox v-if="currentDepartment" v-model="recursive">包含子部门</a-checkbox></div>
      <div class="toolbar-actions"><a-dropdown :disabled="!selected.length" @select="key=>key==='move'?moveModal=true:batch(key==='enable')"><a-button :disabled="!selected.length">批量操作 <icon-down/></a-button><template #content><a-doption value="move">调整部门</a-doption><a-doption value="enable">批量启用</a-doption><a-doption value="disable">批量停用</a-doption></template></a-dropdown></div>
    </div>
<a-table :data="filtered" row-key="id" v-model:selected-keys="selected" :row-selection="{type:'checkbox',showCheckedAll:true}" :pagination="{pageSize:10,showTotal:true,showPageSize:true}" :bordered="false" :scroll="{x:840}" size="medium"><template #columns><a-table-column title="姓名" :width="190"><template #cell="{record}"><div class="member-cell"><a-avatar :size="32" :class="record.active?'':'inactive-avatar'">{{record.displayName.slice(0,1)}}</a-avatar><div><strong>{{record.displayName}}</strong><small>{{profile(record.id).jobTitle||'—'}}</small></div><a-tag v-if="record.role==='OWNER'" size="small">所有者</a-tag></div></template></a-table-column><a-table-column title="部门" :width="110"><template #cell="{record}">{{departmentName(profile(record.id).departmentId)}}</template></a-table-column><a-table-column title="登录账号" :width="190"><template #cell="{record}"><div>{{profile(record.id).username||record.email}}</div><small class="muted" v-if="profile(record.id).username">{{record.email}}</small></template></a-table-column><a-table-column title="角色" :width="85"><template #cell="{record}">{{roleLabel(record.role)}}</template></a-table-column><a-table-column title="状态" :width="85"><template #cell="{record}"><span class="member-status" :class="{inactive:!record.active}">{{record.active?'已启用':'已停用'}}</span></template></a-table-column><a-table-column title="操作" :width="140" fixed="right"><template #cell="{record}"><div class="member-row-actions"><a-button type="text" size="small" :disabled="!canEdit(record)" @click="openMember(record)">编辑</a-button><a-dropdown @select="()=>toggle(record)"><a-button type="text" size="small" :disabled="!canEdit(record)">更多<icon-down/></a-button><template #content><a-doption value="toggle">{{record.active?'停用成员':'启用成员'}}</a-doption></template></a-dropdown></div></template></a-table-column></template><template #empty><a-empty description="暂无符合条件的成员"/></template></a-table>
  </div>
</div></section></template>
<template v-else-if="page==='overview'"><div class="stats"><section class="stat"><span class="stat-icon stat-icon-members" aria-hidden="true"><icon-user-group/></span><span>组织成员</span><strong>{{members.length}}</strong><small>{{members.filter(m=>m.active).length}} 人已启用</small></section><section class="stat"><span class="stat-icon stat-icon-departments" aria-hidden="true"><icon-mind-mapping/></span><span>组织部门</span><strong>{{organization.departments.length}}</strong><small>按部门管理人员归属</small></section><section class="stat"><span class="stat-icon stat-icon-admins" aria-hidden="true"><icon-idcard/></span><span>管理员</span><strong>{{members.filter(m=>m.role!=='MEMBER').length}}</strong><small>含组织所有者</small></section></div><section class="content-panel"><h2>组织管理</h2><p class="muted">成员身份由企业服务统一管理，DSH 通过企业身份插件接入。</p><div class="quick-actions"><a-button @click="navigate('members')">成员与部门</a-button><a-button @click="navigate('roles')">角色权限</a-button><a-button @click="navigate('visibility')">通讯录范围</a-button></div></section></template>
<section v-else-if="page==='roles'" class="content-panel"><h2>角色权限</h2><p class="muted">当前采用三个固定角色。管理员可只读查阅本组织会话，查阅记入操作记录；普通成员只能访问自己的会话。</p><a-table :data="permissionRows" :pagination="false" :bordered="false"><template #columns><a-table-column title="权限项" data-index="action"/><a-table-column title="所有者" data-index="owner"/><a-table-column title="管理员" data-index="admin"/><a-table-column title="普通成员" data-index="member"/></template></a-table><p class="muted">在成员与部门中编辑成员角色。只有所有者可以任命或调整管理员。</p></section>
<section v-else-if="page==='visibility'" class="content-panel policy-panel"><h2>通讯录范围</h2><p class="muted">影响 DSH 会话中 @ 同事目录及新的分享请求，由服务端执行。</p><div class="policy-row"><div><h3>同事可见范围</h3><p>选择成员能查找到哪些同事</p></div><a-radio-group v-model="policy.directoryScope" :disabled="!owner"><a-radio value="ORGANIZATION">全组织成员</a-radio><a-radio value="DEPARTMENT">仅同部门成员</a-radio></a-radio-group></div><div class="policy-row"><div><h3>允许新的协作分享</h3><p>关闭后不能创建新分享；已有分享仍仅双方可查看</p></div><a-switch v-model="policy.sharingEnabled" :disabled="!owner"/></div><a-alert>同部门按主部门判断，不包含子部门；未分配部门的成员互相可见。停用成员立即从通讯录移除。</a-alert><div class="policy-footer"><a-button type="primary" :disabled="!owner" @click="savePolicy">保存策略</a-button><span class="muted">仅组织所有者可修改</span></div></section>
<section v-else-if="page==='models'" class="content-panel model-panel">
<div class="provider-heading"><div><h2>模型服务</h2><p class="muted">管理公司模型接口。成员通过 DSH 官方「自定义模型 API」连接内部接口。</p></div><a-button @click="addProvider">添加接口</a-button></div>
<form class="model-form" @submit.prevent="saveModels">
<a-empty v-if="!providerConfig.providers.length" description="尚未配置模型接口，点击添加接口开始"/>
<article v-for="(provider,index) in providerConfig.providers" :key="provider.id||index" class="provider-card" :class="{collapsed:isProviderCollapsed(provider.id)}">
<div class="provider-heading">
  <div class="provider-title">
    <h3>{{provider.displayName||'新模型接口'}}</h3>
    <span class="provider-status" :class="provider.enabled?'on':'off'">{{provider.enabled?'已启用':'未启用'}}</span>
  </div>
  <div class="provider-actions">
    <a-switch v-model="provider.enabled" size="small" aria-label="启用此接口"/>
    <a-button size="mini" @click="toggleProvider(provider.id)">{{isProviderCollapsed(provider.id)?'展开':'折叠'}}<icon-down class="provider-toggle-icon" :class="{open:!isProviderCollapsed(provider.id)}"/></a-button>
    <a-button size="mini" status="danger" @click="removeProvider(index)">移除</a-button>
  </div>
</div>
<template v-if="isProviderCollapsed(provider.id)">
<div class="provider-summary">
  <div class="model-field"><span class="field-label">显示名称</span><a-input v-model="provider.displayName" aria-label="显示名称" placeholder="公司 DeepSeek"/></div>
  <div class="model-field"><span class="field-label">上游 API 地址</span><a-input v-model="provider.baseUrl" aria-label="上游 API 地址" placeholder="http://10.0.0.1:6005/v1 或 https://api.deepseek.com"/></div>
</div>
</template>
<template v-else>
<div class="provider-grid"><div class="model-field"><span class="field-label">接口 ID</span><a-input v-model="provider.id" :disabled="provider.hasKey" aria-label="接口 ID" placeholder="company-deepseek"/><small class="muted">小写字母开头，支持数字、短横线和下划线。</small></div><div class="model-field"><span class="field-label">显示名称</span><a-input v-model="provider.displayName" aria-label="显示名称" placeholder="公司 DeepSeek"/></div></div>
<div class="model-field"><span class="field-label">上游 API 地址</span><a-input v-model="provider.baseUrl" aria-label="上游 API 地址" placeholder="http://10.0.0.1:6005/v1 或 https://api.deepseek.com"/><small class="muted">允许 http/https；内网现场可用 http。</small></div>
<div class="model-field"><span class="field-label">供应商 API Key</span><a-input-password v-model="provider.apiKey" aria-label="供应商 API Key" :placeholder="provider.hasKey?'已配置，留空保留原密钥':'输入供应商 API Key'" autocomplete="new-password"/><div v-if="provider.hasKey"><a-button size="small" @click="revealKey(provider)">{{revealedKeys[provider.id]?'隐藏已保存 Key':'查看已保存 Key'}}</a-button><code v-if="revealedKeys[provider.id]" class="revealed-key">{{revealedKeys[provider.id]}}</code></div></div>
<div class="model-field"><span class="field-label">API 协议</span><a-radio-group v-model="provider.protocol" type="button" aria-label="API 协议"><a-radio value="openai-completions">OpenAI Chat Completions</a-radio><a-radio value="anthropic-messages">Anthropic Messages</a-radio></a-radio-group><small class="muted">选择上游支持的协议；成员配置该模型时选择同一协议。</small></div>
<div class="provider-heading"><h4>模型目录</h4><a-button size="small" @click="addModel(provider)">添加模型</a-button></div>
<p v-if="!provider.models.length" class="muted">启用接口前，请添加至少一个模型。</p>
<div v-for="(model,modelIndex) in provider.models" :key="modelIndex" class="model-catalog-row">
<div class="provider-grid"><div class="model-field"><span class="field-label">模型 ID</span><a-input v-model="model.id" aria-label="模型 ID" placeholder="deepseek-flash"/></div><div class="model-field"><span class="field-label">模型名称</span><a-input v-model="model.displayName" aria-label="模型名称" placeholder="DeepSeek Flash"/></div><div class="model-field"><span class="field-label">上下文窗口（可选）</span><a-input-number v-model="model.contextWindow" :min="1" :max="100000000" aria-label="上下文窗口" placeholder="例如 256000"/></div><div class="model-field"><span class="field-label">最大输出 token（可选）</span><a-input-number v-model="model.maxOutputTokens" :min="1" :max="100000000" aria-label="最大输出 token" placeholder="例如 32000"/></div></div>
<div class="provider-heading"><a-checkbox v-model="model.images">支持图片输入</a-checkbox><a-button type="text" status="danger" @click="provider.models.splice(modelIndex,1)">移除模型</a-button></div></div>
<small class="muted">已启用接口的模型 ID 不可重复；目录参数用于描述模型能力。</small>
</template>
</article>
<div class="model-section"><h3>成员访问</h3><p class="muted">供应商密钥只在服务器使用。内部 Key 供成员调用，不能登录管理后台。</p><div class="model-field"><span class="field-label">内部访问 Key</span><a-input-password v-model="gatewayKey" aria-label="内部访问 Key" :placeholder="gateway.hasAccessKey?'已配置，留空保留内部 Key':'设置至少 32 位的内部访问 Key'" autocomplete="new-password"/><div v-if="gateway.hasAccessKey"><a-button size="small" @click="revealKey()">{{revealedKeys.__internal?'隐藏已保存 Key':'查看已保存 Key'}}</a-button><code v-if="revealedKeys.__internal" class="revealed-key">{{revealedKeys.__internal}}</code></div><small class="muted">更换后旧 Key 立即失效。</small></div><div class="model-endpoint"><span>内部 API 路径</span><code>/api/model-gateway/v1</code></div><small class="muted">在此路径前加服务器对成员开放的地址。成员可获取模型目录，再选择相应接口协议。</small></div>
<div class="model-actions"><a-button type="primary" html-type="submit" :loading="saving">保存配置</a-button></div>
</form></section><section v-else-if="page==='sessions'" class="content-panel"><h2>会话查阅</h2><p class="muted">管理员可只读查看本组织成员的聊天正文，查看会记入操作记录。</p><div class="table-toolbar session-search"><a-input-search v-model="sessionSearch" allow-clear placeholder="搜索成员或正文内容" @search="searchSessions" @press-enter="searchSessions"/><a-button @click="resetSessionSearch">重置</a-button></div><a-table :data="sessions" :pagination="false" :bordered="false"><template #columns><a-table-column title="成员" data-index="memberName"/><a-table-column title="会话 ID" data-index="sessionId" ellipsis/><a-table-column title="创建时间"><template #cell="{record}">{{new Date(record.createdAt).toLocaleString()}}</template></a-table-column><a-table-column title="操作"><template #cell="{record}"><a-button type="text" @click="viewSession(record)">查看正文</a-button></template></a-table-column></template></a-table><a-space><a-button :disabled="sessionOffset===0" @click="sessionOffset-=50;loadSessions()">上一页</a-button><a-button :disabled="sessions.length&lt;50" @click="sessionOffset+=50;loadSessions()">下一页</a-button></a-space></section>
<section v-else-if="page==='audit'" class="content-panel"><h2>操作记录</h2><p class="muted">记录组织管理与协作操作，不展示成员私有会话正文。最近 100 条。</p><a-table :data="audits" row-key="id" :bordered="false"><template #columns><a-table-column title="操作时间" :width="170"><template #cell="{record}">{{new Date(record.occurredAt).toLocaleString()}}</template></a-table-column><a-table-column title="操作人" :width="130"><template #cell="{record}">{{members.find(m=>m.id===record.actorId)?.displayName||'已移除成员'}}</template></a-table-column><a-table-column title="操作"><template #cell="{record}">{{auditLabel(record.action)}}</template></a-table-column><a-table-column title="对象 ID" data-index="targetId" ellipsis/></template></a-table></section>
<section v-else class="org-profile">
  <div class="content-panel org-profile-head">
    <a-avatar class="org-avatar" shape="square" :size="48"><icon-idcard/></a-avatar>
    <div class="org-identity">
      <div class="org-name-row"><h2>{{organization.name}}</h2><span class="org-role">{{roleLabel(me.role)}}</span></div>
      <p class="muted">{{me.email}}</p>
    </div>
    <a-button v-if="owner" @click="openOrgName">修改企业名称</a-button>
  </div>

  <div class="org-detail-grid">
    <section class="content-panel">
      <h3>基本信息</h3>
      <dl class="org-facts">
        <div><dt>登录方式</dt><dd>邮箱 / 管理员设置的登录用户名</dd></div>
        <div><dt>运行端</dt><dd>通过外置企业身份与协作插件接入 DSH</dd></div>
        <div><dt>安装标识</dt><dd class="org-installation"><code>{{ license?.installationId || '—' }}</code><a-button type="text" size="small" @click="copyInstallation">复制</a-button></dd></div>
      </dl>
    </section>

    <section class="content-panel">
      <div class="org-card-heading">
        <h3>企业授权</h3>
        <span class="org-license-status" :class="{usable:license?.status==='active', pending:['pending','expiring'].includes(license?.status), invalid:['invalid','expired'].includes(license?.status)}">{{ licenseStatusText }}</span>
      </div>
      <dl class="org-facts">
        <div><dt>授权客户</dt><dd>{{ license?.customer || '—' }}</dd></div>
        <div><dt>席位</dt><dd>{{ license ? license.seatsUsed + ' / ' + (license.seats ?? '—') : '—' }}</dd></div>
      </dl>
      <label v-if="owner" class="license-upload">上传许可证<input type="file" accept="application/json,.json" @change="uploadLicense"/></label>
    </section>
  </div>

  <section class="content-panel">
    <h3>功能授权</h3>
    <dl class="org-features">
      <div><dt>同事分享</dt><dd><span class="member-status" :class="{inactive:!license?.features?.sharing}">{{ featureText('sharing') }}</span></dd></div>
      <div><dt>模型转发</dt><dd><span class="member-status" :class="{inactive:!license?.features?.modelGateway}">{{ featureText('modelGateway') }}</span></dd></div>
      <div><dt>会话查阅</dt><dd><span class="member-status" :class="{inactive:!license?.features?.sessionView}">{{ featureText('sessionView') }}</span></dd></div>
    </dl>
  </section>
</section>
</main>
</div>
</div>
<a-drawer :visible="!!sessionDetail" title="会话正文" :width="720" :footer="false" @cancel="sessionDetail=null;sessionMessages=[]"><p class="muted">{{sessionDetail?.memberName}} · 只读查看<span v-if="sessionSearch.trim()"> · 已高亮「{{sessionSearch.trim()}}」</span></p><a-empty v-if="!sessionMessages.length" description="当前记录没有聊天正文"/><article v-for="message in sessionMessages" :key="message.seq" class="session-message"><strong>{{message.role==='user'?'用户':'助手'}}</strong><small class="muted"> · {{new Date(message.time).toLocaleString()}}</small><pre class="session-body" v-html="highlightMessageText(message.content)"></pre></article><a-button v-if="sessionMore" @click="viewSession(sessionDetail,true)">加载更多</a-button></a-drawer>
<component
  :is="memberFormInModal ? Modal : Drawer"
  v-model:visible="drawer" :title="editing?'编辑成员':'添加成员'"
  :width="520"
  :unmount-on-close="true"
><div class="drawer-section-title">基本信息</div><a-form class="member-form" :model="form" layout="vertical"><a-form-item label="姓名" required><a-input v-model="form.displayName" :max-length="64" placeholder="输入成员姓名"/></a-form-item><a-form-item label="主部门"><a-select v-model="form.departmentId" :options="deptOptions" allow-clear placeholder="选择主部门"/></a-form-item><a-form-item label="邮箱" required><a-input v-model="form.email" :disabled="!!editing" placeholder="name@company.com"/></a-form-item><a-form-item label="登录用户名" help="由管理员设置，2–64 位字母、数字、点、下划线或短横线"><a-input v-model="form.username" placeholder="例如 zhangsan"/></a-form-item><div class="drawer-section-title">组织与岗位</div><a-form-item label="组织角色"><a-select v-model="form.role" :disabled="!owner"><a-option value="MEMBER">成员</a-option><a-option value="ADMIN">管理员</a-option></a-select></a-form-item><a-form-item label="工号"><a-input v-model="form.employeeNumber" :max-length="64"/></a-form-item><a-form-item label="职位"><a-input v-model="form.jobTitle" :max-length="64"/></a-form-item></a-form><a-alert v-if="!editing">直接添加后生成一次性临时密码，成员首次登录须修改。当前不发送邀请邮件。</a-alert><template #footer><a-space><a-button @click="drawer=false">取消</a-button><a-button type="primary" :loading="saving" @click="saveMember">保存</a-button></a-space></template>
</component>
<a-modal v-model:visible="deptModal" :title="deptEditing?'编辑部门':'添加部门'" @before-ok="async()=>{await saveDepartment();return !deptModal}"><a-form :model="deptForm" layout="vertical"><a-form-item label="部门名称" required><a-input v-model="deptForm.name" :max-length="64"/></a-form-item><a-form-item label="上级部门"><a-select v-model="deptForm.parentId" :options="deptOptions.filter(d=>d.value!==deptEditing?.id)" allow-clear placeholder="不选则为一级部门"/></a-form-item></a-form></a-modal>
<a-modal v-model:visible="orgNameModal" title="修改企业名称" @before-ok="saveOrgName"><a-form :model="orgNameForm" layout="vertical"><a-form-item label="企业名称" required><a-input v-model="orgNameForm.name" :max-length="160" placeholder="输入企业名称" allow-clear/></a-form-item></a-form></a-modal>
<a-modal v-model:visible="moveModal" title="批量调整部门" @before-ok="async()=>{await moveMembers();return !moveModal}"><p>调整所选 {{selected.length}} 位成员的主部门。</p><a-select v-model="moveDepartment" :options="deptOptions" allow-clear placeholder="选择部门（清空为未分配）"/></a-modal>
<a-modal :visible="!!secret" title="成员临时密码" :footer="false" @cancel="secret=''"><p>请通过安全渠道交给成员。关闭后不会再次显示。</p><code class="credential">{{secret}}</code><a-button type="primary" @click="secret=''">我已记录</a-button></a-modal>
</template>
