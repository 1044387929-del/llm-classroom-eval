# 管理后台中间件：所有 /manage/* 请求（除登录、登出）未登录时统一重定向到 /manage/login

from django.shortcuts import redirect


class ManageLoginRequiredMiddleware:
    """
    对任意访问 /manage/ 的请求：若未登录或非 staff，则重定向到 /manage/login/，
    并携带 next 参数，便于登录后回到原页面。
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

        if not request.user.is_authenticated or not request.user.is_staff:
            login_url = '/manage/login/'
            next_url = request.get_full_path()
            if next_url:
                from urllib.parse import urlencode
                login_url = f'{login_url}?{urlencode({"next": next_url})}'
            return redirect(login_url)

        return self.get_response(request)
