"""Pone los roles del usuario a disposición de TODAS las plantillas HTML."""
from .models import Alerta
from .permissions import es_admin, puede_operar


def roles(request):
    user = request.user
    contexto = {"es_admin": False, "puede_operar": False, "alertas_pendientes": 0}
    if user.is_authenticated:
        contexto["es_admin"] = es_admin(user)
        contexto["puede_operar"] = puede_operar(user)
        contexto["alertas_pendientes"] = Alerta.objects.filter(leida=False).count()
    return contexto
