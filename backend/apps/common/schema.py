"""API 文档（drf-spectacular）通用定义。

本项目所有接口统一返回 {code, message, data} 结构，
函数式视图（@api_view）若不加注解，drf-spectacular 无法推断序列化器，
会在 schema 生成时输出大量 "unable to guess serializer" 错误。
统一用 ApiEnvelopeSerializer 标注即可。
"""
from rest_framework import serializers


class ApiEnvelopeSerializer(serializers.Serializer):
    """统一响应外壳：{code, message, data}"""
    code = serializers.IntegerField(help_text="0 表示成功，其余为 HTTP 错误码")
    message = serializers.CharField(help_text="提示信息")
    data = serializers.JSONField(allow_null=True, help_text="业务数据")
