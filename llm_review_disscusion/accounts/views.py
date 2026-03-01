from django.core.files.storage import default_storage
from django.http import HttpResponse
from django.template.loader import render_to_string
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status


class LoginAPIView(APIView):
    """GET 返回登录页（前端用 JS 调用 /api/jwt/create/ 获取 token）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("login.html", {"request": request})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class HomeAPIView(APIView):
    """GET 返回首页 HTML，页面内通过 localStorage 的 token 请求 /api/users/me/ 展示用户。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("home.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class LogoutAPIView(APIView):
    """GET 重定向到登录页；前端登出主要靠清除 localStorage 再跳转。"""
    permission_classes = [AllowAny]

    def get(self, request):
        from django.shortcuts import redirect
        return redirect("login")


class MyDiscussionsPageView(APIView):
    """GET 返回「我的讨论」列表页 HTML，页面内用 JWT 请求 /api/discussions/student/mine/ 展示简单列表。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("my_discussions.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class DiscussionDetailPageView(APIView):
    """GET 返回某场讨论的详情页 HTML，页面内用 JWT 请求 /api/discussions/student/mine/<id>/ 展示完整内容。"""
    permission_classes = [AllowAny]

    def get(self, request, discussion_id):
        html = render_to_string("discussion_detail.html", {"discussion_id": discussion_id})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class ReferenceDocsPageView(APIView):
    """GET 返回参考文档页（学生用简单界面）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("reference_docs.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class ProfilePageView(APIView):
    """GET 返回当前用户基本信息页，页面内用 JWT 请求 /api/users/me/ 展示。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("profile.html", {"request": request})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TeacherMyDiscussionsPageView(APIView):
    """教师：查看自己相关的讨论，列表页（与学生的 my_discussions 结构一致）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("teacher_my_discussions.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TeacherDiscussionDetailPageView(APIView):
    """教师：某场讨论的详情页，复用 discussion_detail 模板，传入 api_segment='teacher'。"""
    permission_classes = [AllowAny]

    def get(self, request, discussion_id):
        html = render_to_string("discussion_detail.html", {
            "discussion_id": discussion_id,
            "api_segment": "teacher",
        })
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TeacherSearchDiscussionsPageView(APIView):
    """教师：按条件搜索讨论（占位页，后端逻辑待实现）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("teacher_search_discussions.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TeacherAllDiscussionsPageView(APIView):
    """教师：查看所有其他讨论的基本信息（非自己所教班级的讨论）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("teacher_all_discussions.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TeacherAllDiscussionDetailPageView(APIView):
    """教师：某场讨论详情（只读，讨论须非自己所教班级）。"""
    permission_classes = [AllowAny]

    def get(self, request, discussion_id):
        html = render_to_string("discussion_detail.html", {
            "discussion_id": discussion_id,
            "api_segment": "teacher_all",
        })
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class BrowseHistoryPageView(APIView):
    """GET 返回浏览历史独立页面，页面内用 JWT 请求 /api/discussions/browse-history/ 展示列表。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("browse_history.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class AvatarUploadAPIView(APIView):
    """POST 上传头像，需 JWT。文件自动按学号/工号命名并写入数据库。"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        avatar_file = request.FILES.get('avatar')
        if not avatar_file:
            return Response({'error': '请选择要上传的图片'}, status=status.HTTP_400_BAD_REQUEST)
        allowed_types = ('image/jpeg', 'image/png', 'image/gif', 'image/webp')
        if avatar_file.content_type and avatar_file.content_type not in allowed_types:
            return Response({'error': '仅支持 JPG、PNG、GIF、WebP 格式'}, status=status.HTTP_400_BAD_REQUEST)
        user = request.user
        if user.avatar:
            try:
                default_storage.delete(user.avatar.name)
            except Exception:
                pass
        user.avatar = avatar_file
        user.save()
        url = user.avatar.url
        if request:
            url = request.build_absolute_uri(url)
        return Response({'avatar_url': url}, status=status.HTTP_200_OK)
