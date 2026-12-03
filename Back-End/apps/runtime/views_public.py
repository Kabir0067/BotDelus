"""Public endpoints: Telegram webhook, website chat widget (script + API)."""
from __future__ import annotations

import hmac
import json
import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import permissions, serializers
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bots.models import Bot
from apps.common.exceptions import AppError
from apps.common.i18n import get_request_language
from apps.common.throttles import PublicChatThrottle

from .channels import _web_bot, web_history, web_message
from .models import ProcessedUpdate

logger = logging.getLogger("botdelus.runtime")


@csrf_exempt
@require_POST
def telegram_webhook(request, bot_id):
    bot = Bot.objects.alive().filter(pk=bot_id).only("id", "webhook_secret").first()
    if bot is None:
        return JsonResponse({"ok": False}, status=404)
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not hmac.compare_digest(secret.encode(), bot.webhook_secret.encode()):
        return JsonResponse({"ok": False}, status=403)
    try:
        update = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"ok": True})
    update_id = update.get("update_id")
    if update_id is not None:
        try:
            with transaction.atomic():
                ProcessedUpdate.objects.create(bot_id=bot.pk, update_id=int(update_id))
        except IntegrityError:
            return JsonResponse({"ok": True, "duplicate": True})
    from .tasks import process_telegram_update

    try:
        process_telegram_update.delay(str(bot.pk), update)
    except Exception:  # never make Telegram retry because of our bug
        logger.exception("Could not process Telegram update for bot %s", bot.pk)
    return JsonResponse({"ok": True})


# --------------------------------------------------------------------------- public web chat API
class ChatButtonSerializer(serializers.Serializer):
    id = serializers.CharField()
    label = serializers.CharField()


class ChatMessageOutSerializer(serializers.Serializer):
    text = serializers.CharField(allow_blank=True)
    buttons = ChatButtonSerializer(many=True)
    links = serializers.ListField(child=serializers.DictField())
    image_url = serializers.CharField(allow_blank=True)
    file_url = serializers.CharField(allow_blank=True)
    ai = serializers.BooleanField()


class ChatRequestSerializer(serializers.Serializer):
    session_id = serializers.CharField(max_length=64, required=False, allow_blank=True)
    text = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    button = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    start = serializers.BooleanField(default=False, help_text="Open the chat (sends the greeting once)")
    name = serializers.CharField(max_length=150, required=False, allow_blank=True)


class ChatResponseSerializer(serializers.Serializer):
    session_id = serializers.CharField()
    messages = ChatMessageOutSerializer(many=True)
    resumed = serializers.BooleanField()


class WidgetConfigSerializer(serializers.Serializer):
    bot_id = serializers.UUIDField()
    name = serializers.CharField()
    avatar_url = serializers.CharField(allow_blank=True)
    language = serializers.CharField()
    settings = serializers.DictField()
    show_branding = serializers.BooleanField()


class HistoryItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    direction = serializers.CharField()
    sender = serializers.CharField()
    text = serializers.CharField(allow_blank=True)
    buttons = ChatButtonSerializer(many=True)
    links = serializers.ListField(child=serializers.DictField())
    image_url = serializers.CharField(allow_blank=True)
    file_url = serializers.CharField(allow_blank=True)
    created_at = serializers.CharField()


class PublicView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []
    throttle_classes = [PublicChatThrottle]

    def bot(self, bot_id) -> Bot:
        bot = _web_bot(bot_id)
        if bot is None:
            raise AppError("bots.widget_unavailable", 404)
        return bot


class WidgetConfigView(PublicView):
    @extend_schema(tags=["Public"], summary="Web widget configuration", auth=[], responses={200: WidgetConfigSerializer})
    def get(self, request, bot_id):
        from apps.billing.services import has_feature

        bot = self.bot(bot_id)
        web = bot.web_settings or {}
        show_branding = web.get("show_branding", True) or not has_feature(bot.workspace, "remove_branding")
        return Response({"bot_id": bot.pk, "name": bot.name, "avatar_url": bot.avatar_url,
                         "language": bot.resolved_language(get_request_language(request)),
                         "settings": {k: v for k, v in web.items() if k != "show_branding"},
                         "show_branding": bool(show_branding)})


class WidgetChatView(PublicView):
    @extend_schema(tags=["Public"], summary="Send a message to the bot from the website widget", auth=[],
                   request=ChatRequestSerializer, responses={200: ChatResponseSerializer})
    def post(self, request, bot_id):
        bot = self.bot(bot_id)
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if not data["start"] and not data.get("text") and not data.get("button"):
            raise AppError("runtime.empty_message", field="text")
        result = web_message(bot, session_id=data.get("session_id") or None, text=data.get("text", ""),
                             button=data.get("button", ""), start=data["start"],
                             language=get_request_language(request),
                             profile={"first_name": data.get("name", "")} if data.get("name") else None)
        return Response(result)


class ChatUploadSerializer(serializers.Serializer):
    session_id = serializers.CharField(max_length=64)
    file = serializers.FileField()
    text = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


UPLOAD_TYPES = ("image/", "audio/", "video/", "application/pdf", "application/msword",
                "application/vnd.openxmlformats-officedocument", "text/plain")


class WidgetUploadView(PublicView):
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(tags=["Public"], summary="Send a file / photo / voice from the website widget", auth=[],
                   request={"multipart/form-data": ChatUploadSerializer}, responses={200: ChatResponseSerializer})
    def post(self, request, bot_id):
        bot = self.bot(bot_id)
        serializer = ChatUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        upload = serializer.validated_data["file"]
        if upload.size > settings.WEB_UPLOAD_MAX_MB * 1024 * 1024:
            raise AppError("runtime.upload_too_large", field="file", mb=settings.WEB_UPLOAD_MAX_MB)
        if not (getattr(upload, "content_type", "") or "").startswith(UPLOAD_TYPES):
            raise AppError("runtime.upload_type", field="file")
        return Response(web_message(bot, session_id=serializer.validated_data["session_id"],
                                    text=serializer.validated_data.get("text", ""), upload=upload,
                                    language=get_request_language(request)))


class WidgetHistoryView(PublicView):
    @extend_schema(tags=["Public"], summary="Chat history / poll for operator replies", auth=[],
                   parameters=[OpenApiParameter("after", int, required=False)],
                   responses={200: HistoryItemSerializer(many=True)})
    def get(self, request, bot_id, session_id):
        bot = self.bot(bot_id)
        after = request.query_params.get("after")
        return Response(web_history(bot, session_id[:64], int(after) if after and after.isdigit() else None))


WIDGET_JS = r"""(function(){
if(window.__botdelus_loaded__)return;window.__botdelus_loaded__=true;
var API="%(api)s",BOT="%(bot)s",KEY="botdelus_session_"+BOT,sid=null,lastId=0,opened=false,timer=null,cfg={};
try{sid=localStorage.getItem(KEY)||localStorage.getItem("botgrid_session_"+BOT)}catch(e){}
function esc(s){return String(s||"").replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function fmt(s){return esc(s).replace(/\*\*(.+?)\*\*/g,"<b>$1</b>").replace(/\n/g,"<br>")}
function req(m,u,b){return fetch(API+u,{method:m,headers:{"Content-Type":"application/json","Accept-Language":navigator.language||"en"},body:b?JSON.stringify(b):undefined}).then(function(r){return r.json()})}
var color="#5b4cf0",root=document.createElement("div");root.id="botdelus-widget";document.body.appendChild(root);
function css(){var s=document.createElement("style");s.textContent="#botdelus-widget{position:fixed;bottom:20px;"+(cfg.position==="left"?"left":"right")+":20px;z-index:2147483000;font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif}"+
"#bg-btn{width:60px;height:60px;border-radius:50%%;border:0;cursor:pointer;background:"+color+";color:#fff;box-shadow:0 8px 24px rgba(0,0,0,.2);font-size:26px}"+
"#bg-panel{display:none;flex-direction:column;width:360px;max-width:calc(100vw - 32px);height:540px;max-height:calc(100vh - 110px);background:#fff;border-radius:18px;box-shadow:0 16px 48px rgba(0,0,0,.22);overflow:hidden;margin-bottom:14px}"+
"#bg-head{background:"+color+";color:#fff;padding:16px}#bg-head b{display:block;font-size:16px}#bg-head small{opacity:.85}"+
"#bg-msgs{flex:1;overflow-y:auto;padding:14px;background:#f6f7fb}.bg-m{max-width:82%%;padding:10px 13px;border-radius:14px;margin:6px 0;font-size:14px;line-height:1.45;word-wrap:break-word}"+
".bg-bot{background:#fff;color:#1f2337;border-bottom-left-radius:4px;box-shadow:0 1px 2px rgba(0,0,0,.06)}.bg-user{background:"+color+";color:#fff;margin-left:auto;border-bottom-right-radius:4px}"+
".bg-btns{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 8px}.bg-btns button,.bg-btns a{border:1px solid "+color+";color:"+color+";background:#fff;border-radius:999px;padding:6px 12px;font-size:13px;cursor:pointer;text-decoration:none}"+
".bg-m img{max-width:100%%;border-radius:10px;margin-top:6px}#bg-form{display:flex;border-top:1px solid #eceef5}#bg-in{flex:1;border:0;padding:14px;font-size:14px;outline:none}"+
"#bg-send{border:0;background:none;color:"+color+";font-weight:700;padding:0 16px;cursor:pointer}#bg-brand{text-align:center;font-size:11px;color:#9aa0b8;padding:6px}#bg-brand a{color:#9aa0b8}";document.head.appendChild(s)}
function render(){css();root.innerHTML='<div id="bg-panel"><div id="bg-head"><b>'+esc(cfg.settings.title||cfg.name)+'</b><small>'+esc(cfg.settings.subtitle||"")+'</small></div><div id="bg-msgs"></div><form id="bg-form"><input id="bg-in" autocomplete="off" placeholder="'+esc(cfg.settings.placeholder||(cfg.language==="ru"?"Напишите сообщение…":cfg.language==="tg"?"Паём нависед…":"Type a message…"))+'"><label id="bg-att" title="file" style="cursor:pointer;padding:0 8px;align-self:center;font-size:18px">📎<input id="bg-file" type="file" accept="image/*,audio/*,video/*,.pdf,.doc,.docx,.txt" style="display:none"></label><button id="bg-send" type="submit">➤</button></form>'+(cfg.show_branding?'<div id="bg-brand">⚡ <a href="https://botdelus.app" target="_blank" rel="noopener">BotDelus</a></div>':'')+'</div><button id="bg-btn" aria-label="Chat">💬</button>';
document.getElementById("bg-btn").onclick=toggle;document.getElementById("bg-file").onchange=function(e){var f=e.target.files[0];if(!f||!sid)return;var fd=new FormData();fd.append("session_id",sid);fd.append("file",f);add({},"📎 "+f.name);fetch(API+"/chat/upload/",{method:"POST",body:fd}).then(function(r){return r.json()}).then(handle);e.target.value=""};document.getElementById("bg-form").onsubmit=function(e){e.preventDefault();var i=document.getElementById("bg-in"),v=i.value.trim();if(!v)return;i.value="";send({text:v},v)};
if(cfg.settings.open_on_load)toggle()}
function add(m,user){var box=document.getElementById("bg-msgs");if(m.text||user){var d=document.createElement("div");d.className="bg-m "+(user?"bg-user":"bg-bot");d.innerHTML=fmt(user||m.text)+(m.image_url?'<img src="'+esc(m.image_url)+'">':"")+(m.file_url?'<br><a href="'+esc(m.file_url)+'" target="_blank">📎 file</a>':"");box.appendChild(d)}
if(!user&&((m.buttons&&m.buttons.length)||(m.links&&m.links.length))){var w=document.createElement("div");w.className="bg-btns";(m.buttons||[]).forEach(function(b){var x=document.createElement("button");x.textContent=b.label;x.onclick=function(){send({button:b.id},b.label)};w.appendChild(x)});(m.links||[]).forEach(function(l){var a=document.createElement("a");a.href=l.url;a.target="_blank";a.rel="noopener";a.textContent=l.label;w.appendChild(a)});box.appendChild(w)}box.scrollTop=box.scrollHeight}
function handle(r){if(r.session_id){sid=r.session_id;try{localStorage.setItem(KEY,sid)}catch(e){}}(r.messages||[]).forEach(function(m){add(m)});sync()}
function send(p,label){if(label)add({},label);p.session_id=sid;req("POST","/chat/",p).then(handle)}
function sync(){if(!sid)return;req("GET","/chat/"+sid+"/messages/"+(lastId?"?after="+lastId:"")).then(function(list){if(!Array.isArray(list))return;list.forEach(function(m){if(m.id>lastId){if(lastId&&m.sender==="operator")add(m);lastId=m.id}})})}
function history(){req("GET","/chat/"+sid+"/messages/").then(function(list){(list||[]).forEach(function(m){add(m,m.direction==="in"?m.text:null);lastId=Math.max(lastId,m.id)})})}
function toggle(){var p=document.getElementById("bg-panel");opened=!opened;p.style.display=opened?"flex":"none";if(opened){if(!document.getElementById("bg-msgs").childNodes.length){if(sid){history()}send({start:true})}timer=setInterval(sync,6000)}else{clearInterval(timer)}}
req("GET","/config/").then(function(c){if(!c||c.error)return;cfg=c;cfg.settings=c.settings||{};color=cfg.settings.color||color;render()});
})();"""


def widget_script(request, bot_id):
    api = f"{settings.BACKEND_URL}/api/v1/public/bots/{bot_id}"
    response = HttpResponse(WIDGET_JS % {"api": api, "bot": bot_id}, content_type="application/javascript")
    response["Cache-Control"] = "public, max-age=300"
    response["Access-Control-Allow-Origin"] = "*"
    return response
