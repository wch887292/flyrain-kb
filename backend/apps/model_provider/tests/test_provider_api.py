"""模型供应商 API 回归测试：CRUD 权限、API Key 掩码、用量统计"""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.users.models import User, Tenant
from apps.common.rbac import ROLE_ADMIN, ROLE_EDITOR, ROLE_USER
from apps.model_provider.models import ModelProvider, ModelUsage


class ModelProviderPermissionTest(TestCase):
    """模型增删改仅 admin 可操作（回归：曾因 _check_role 缺参导致 500）"""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="测试租户")
        self.admin = User.objects.create_user(
            username="admin", password="pass1234", role=ROLE_ADMIN, tenant=self.tenant
        )
        self.editor = User.objects.create_user(
            username="editor", password="pass1234", role=ROLE_EDITOR, tenant=self.tenant
        )
        self.user = User.objects.create_user(
            username="user", password="pass1234", role=ROLE_USER, tenant=self.tenant
        )
        self.client = APIClient()

    def _payload(self, name='测试模型'):
        return {
            'name': name, 'type': 'llm',
            'base_url': 'https://api.example.com/v1',
            'api_key': 'sk-test-1234567890abcdef',
            'model_name': 'test-model-v1',
            'is_default': False,
        }

    def test_admin_can_create_provider(self):
        """admin 创建成功（回归：曾返回 500）"""
        self.client.force_authenticate(user=self.admin)
        resp = self.client.post('/api/model/providers/', self._payload(), format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(ModelProvider.objects.count(), 1)

    def test_editor_cannot_create_provider(self):
        """editor 无权创建"""
        self.client.force_authenticate(user=self.editor)
        resp = self.client.post('/api/model/providers/', self._payload(), format='json')
        self.assertEqual(resp.status_code, 403)

    def test_user_cannot_delete_provider(self):
        """普通用户无权删除"""
        p = ModelProvider.objects.create(
            name='m', type='llm', base_url='https://x/v1',
            api_key='sk-xxx', model_name='m1', tenant=self.tenant
        )
        self.client.force_authenticate(user=self.user)
        resp = self.client.delete(f'/api/model/providers/{p.id}/')
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(ModelProvider.objects.filter(id=p.id).exists())

    def test_authenticated_user_can_list(self):
        """只读接口所有登录用户可访问"""
        self.client.force_authenticate(user=self.user)
        resp = self.client.get('/api/model/providers/')
        self.assertEqual(resp.status_code, 200)


class ProviderApiKeyMaskTest(TestCase):
    """API Key 不得在读取接口中明文返回"""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="测试租户")
        self.admin = User.objects.create_user(
            username="admin", password="pass1234", role=ROLE_ADMIN, tenant=self.tenant
        )
        self.provider = ModelProvider.objects.create(
            name='生产模型', type='llm', base_url='https://api.example.com/v1',
            api_key='sk-abcdefghijklmnop', model_name='prod-v1', tenant=self.tenant,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

    def test_list_masks_api_key(self):
        """列表接口只返回掩码，不返回完整 key"""
        resp = self.client.get('/api/model/providers/')
        self.assertEqual(resp.status_code, 200)
        items = resp.data['results'] if isinstance(resp.data, dict) and 'results' in resp.data else resp.data
        self.assertGreaterEqual(len(items), 1)
        item = items[0]
        self.assertNotIn('api_key', item, '不应返回完整 api_key 字段')
        masked = item.get('api_key_masked', '')
        self.assertIn('...', masked)
        self.assertNotIn('abcdefghijklmnop', masked)

    def test_mask_format(self):
        """掩码格式：前6位...后4位"""
        from apps.model_provider.serializers import ModelProviderSerializer
        masked = ModelProviderSerializer(self.provider).data['api_key_masked']
        self.assertTrue(masked.startswith('sk-abc'))
        self.assertTrue(masked.endswith('mnop'))

    def test_update_without_api_key_keeps_original(self):
        """更新时不传 api_key 应保留原值，不置空"""
        resp = self.client.put(
            f'/api/model/providers/{self.provider.id}/',
            {'name': '改名后', 'type': 'llm', 'base_url': 'https://api.example.com/v1',
             'model_name': 'prod-v1', 'api_key': ''},
            format='json'
        )
        self.assertIn(resp.status_code, (200, 201))
        self.provider.refresh_from_db()
        self.assertEqual(self.provider.api_key, 'sk-abcdefghijklmnop')
        self.assertEqual(self.provider.name, '改名后')


class UsageStatsTest(TestCase):
    """用量统计接口（回归：曾因 tenant 字段和字段歧义返回 500）"""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="测试租户")
        self.admin = User.objects.create_user(
            username="admin", password="pass1234", role=ROLE_ADMIN, tenant=self.tenant
        )
        ModelUsage.objects.create(
            model_type='llm', model_name='test-model',
            prompt_tokens=100, completion_tokens=50, total_tokens=150,
            duration_ms=1200, status='success', user=self.admin,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

    def test_usage_stats_ok(self):
        """统计接口正常返回（回归：曾 500）"""
        resp = self.client.get('/api/model/providers/usage_stats/?days=7')
        self.assertEqual(resp.status_code, 200)
        data = resp.data.get('data', resp.data)
        self.assertIn('total_calls', data)
        self.assertEqual(data['total_calls'], 1)

    def test_usage_stats_readable_by_normal_user(self):
        """只读统计接口普通用户也可访问"""
        normal = User.objects.create_user(
            username="normal", password="pass1234", role=ROLE_USER, tenant=self.tenant
        )
        self.client.force_authenticate(user=normal)
        resp = self.client.get('/api/model/providers/usage_stats/')
        self.assertEqual(resp.status_code, 200)
