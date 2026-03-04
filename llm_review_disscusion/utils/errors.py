"""统一错误响应，便于 debug：返回 detail + error_code，供各 app 的 views 使用。"""
"""
统一错误码与默认文案，按业务模块分组（参考 drf_movie 的 MovieError/UserError/TradeError）。
每项为 (error_code, default_message)，供 utils.errors.err_response 使用。
"""

from rest_framework.response import Response
from rest_framework import status


def err_response(detail, error_code=None, status_code=status.HTTP_400_BAD_REQUEST):
    """构造带 error_code 的 JSON 错误响应。"""
    body = {"detail": detail}
    if error_code:
        body["error_code"] = error_code
    return Response(body, status=status_code)


def err_response_from_code(code, message, status_code, detail_override=None):
    """
    使用 error_codes 中的 (code, message) 构造错误响应。
    若传入 detail_override 则优先作为 detail，否则使用 message。
    用法示例：err_response_from_code(*StudentError.STUDENT_NOT_FOUND, status_code=status.HTTP_403_FORBIDDEN)
    """
    return err_response(detail_override or message, error_code=code, status_code=status_code)

class StudentError:
    """学生相关错误。"""
    STUDENT_NOT_FOUND = ("ERR_STUDENT_NOT_FOUND", "当前账号不是学生或学号不存在。")
    STUDENT_DETAIL = ("ERR_STUDENT_DETAIL", "保存浏览记录或序列化失败。")
    STUDENT_MINE_LIST = ("ERR_STUDENT_MINE_LIST", "服务器内部错误。")


class TeacherError:
    """教师相关错误。"""
    TEACHER_NOT_FOUND = ("ERR_TEACHER_NOT_FOUND", "当前账号不是教师或工号不存在。")
    TEACHER_CLASS_QUERY = ("ERR_TEACHER_CLASS_QUERY", "查询任教班级失败。")
    TEACHER_NO_CLASS = ("ERR_TEACHER_NO_CLASS", "未负责任何班级或讨论不存在。")
    TEACHER_MINE_LIST = ("ERR_TEACHER_MINE_LIST", "加载讨论列表失败。")
    TEACHER_ALL_LIST = ("ERR_TEACHER_ALL_LIST", "加载讨论列表失败。")
    TEACHER_MINE_DETAIL = ("ERR_TEACHER_MINE_DETAIL", "保存浏览记录或序列化失败。")
    TEACHER_ALL_DETAIL = ("ERR_TEACHER_ALL_DETAIL", "保存浏览记录或序列化失败。")


class DiscussionError:
    """讨论查询/权限相关错误。"""
    DISCUSSION_QUERY = ("ERR_DISCUSSION_QUERY", "查询或加载讨论失败。")
    DISCUSSION_LIST = ("ERR_DISCUSSION_LIST", "加载讨论列表失败，请稍后重试。")
    DISCUSSION_CHECK = ("ERR_DISCUSSION_CHECK", "查询讨论权限失败。")
    DISCUSSION_NOT_PARTICIPATED = ("ERR_DISCUSSION_NOT_PARTICIPATED", "未参与该讨论或讨论不存在。")
    DISCUSSION_NOT_FOUND = ("ERR_DISCUSSION_NOT_FOUND", "讨论不存在。")
    DISCUSSION_NOT_OWNED = ("ERR_DISCUSSION_NOT_OWNED", "未负责该讨论或讨论不存在，无法修改。")
    DISCUSSION_NOT_ALL = ("ERR_DISCUSSION_NOT_ALL", "该讨论不存在或属于您所教班级，无法在此查看。")


class PatchError:
    """教师评价 PATCH 请求相关错误。"""
    PATCH_BAD_BODY = ("ERR_PATCH_BAD_BODY", "请求体解析失败。")
    PATCH_INVALID_BODY = ("ERR_PATCH_INVALID_BODY", "请求体必须为 JSON 对象。")
    PATCH_SAVE = ("ERR_PATCH_SAVE", "保存评价或序列化失败。")
    PATCH = ("ERR_PATCH", "更新失败。")


class BrowseHistoryError:
    """浏览历史相关错误。"""
    BROWSE_HISTORY_QUERY = ("ERR_BROWSE_HISTORY_QUERY", "查询浏览历史失败。")
    BROWSE_HISTORY = ("ERR_BROWSE_HISTORY", "加载浏览历史失败。")
