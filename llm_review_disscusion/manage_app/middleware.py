# 管理后台中间件：所有 /manage/* 请求（除登录、登出）未登录时统一重定向到 /manage/login

from django.shortcuts import redirect

# 仅当用户通过 /manage/login/ 成功登录后才会在 Session 中设置此键，避免主站或 admin 的 Session 直接进管理后台
MANAGE_SESSION_KEY = 'manage_login'


class ManageLoginRequiredMiddleware:
    """
    对任意访问 /manage/ 的请求：若未登录或非 staff，或未通过管理端登录页登录，则重定向到 /manage/login/。
    这样即使用户已在主站或 Django Admin 以管理员账号登录，进入 /manage/ 仍会要求先在管理端登录页输入账号密码。
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path.rstrip('/') or request.path
        if not path.startswith('/manage'):
            return self.get_response(request)

        # 允许未登录访问的路径
        if path == '/manage/login' or path == '/manage/logout':
            return self.get_response(request)

        # 必须：已认证 + 是 staff + 曾通过 /manage/login/ 登录（有管理端 Session 标记）
        if not request.user.is_authenticated or not request.user.is_staff or not request.session.get(MANAGE_SESSION_KEY):
            login_url = '/manage/login/'
            next_url = request.get_full_path()
            if next_url:
                from urllib.parse import urlencode
                login_url = f'{login_url}?{urlencode({"next": next_url})}'
            return redirect(login_url)

        return self.get_response(request)
