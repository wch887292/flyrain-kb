import logging
import traceback
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def _extract_message(data) -> str:
    """从 DRF 的错误数据中提取可读消息。
    DRF 的 ValidationError('xxx') 会把 detail 直接设为字符串，
    而其他异常（如 PermissionDenied）返回 {'detail': '...'} 字典。
    """
    if isinstance(data, (str, int, float)):
        return str(data)
    if isinstance(data, list):
        return _extract_message(data[0]) if data else '请求处理失败'
    if isinstance(data, dict):
        # 优先取标准错误键
        for key in ('detail', 'non_field_errors', 'msg', 'message', 'error'):
            if key in data:
                return _extract_message(data[key])
        # 扁平化字段级错误：{field: ['错误']}
        parts = []
        for k, v in data.items():
            parts.append(f'{k}: {_extract_message(v)}')
        return '; '.join(parts) if parts else '请求处理失败'
    return '请求处理失败'


def custom_exception_handler(exc, context):
    """统一异常结构：{code, message, data}"""
    response = exception_handler(exc, context)
    if response is not None:
        message = _extract_message(response.data)
        return Response(
            {'code': response.status_code, 'message': message, 'data': None},
            status=response.status_code
        )
    # 非 DRF 标准异常，记录详细堆栈
    logger.error("未处理异常: %s\n%s", exc, traceback.format_exc())
    return Response(
        {'code': 500, 'message': f'服务器内部错误: {exc}', 'data': None}, status=500
    )


def ok(data=None, message='ok'):
    return Response({'code': 0, 'message': message, 'data': data})


def fail(message='error', code=400, data=None):
    return Response({'code': code, 'message': message, 'data': data}, status=code)


def get_request_tenant(request):
    """从当前登录用户获取所属租户"""
    user = getattr(request, 'user', None)
    if user and getattr(user, 'tenant', None):
        return user.tenant
    return None
