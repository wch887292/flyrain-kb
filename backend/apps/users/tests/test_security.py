"""安全相关回归测试：API Key 掩码、密码修改、首次登录强制改密"""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.users.models import User, Tenant, ApiKey
from apps.common.rbac import ROLE_ADMIN, ROLE_USER


class ApiKeySecurityTest(TestCase):
    """API Key 安全管理：完整 key 仅创建时返回一次"""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="测试租户")
        self.user = User.objects.create_user(
            username="alice", password="pass1234", role=ROLE_USER, tenant=self.tenant
        )
        self.other = User.objects.create_user(
            username="bob", password="pass1234", role=ROLE_USER, tenant=self.tenant
        )
        self.client = APIClient()

    def test_create_returns_full_key_once(self):
        """创建时返回完整 key"""
        self.client.force_authenticate(user=self.user)
        resp = self.client.post('/api/users/api-keys/', {'name': 'CI Key'})
        self.assertEqual(resp.status_code, 200)
        key = resp.data['data']['key']
        self.assertTrue(key)
        self.assertGreater(len(key), 20)

    def test_list_never_exposes_full_key(self):
        """列表接口不得返回完整 key，只有前缀"""
        ApiKey.objects.create(name='k1', user=self.user, tenant=self.tenant, status='active')
        self.client.force_authenticate(user=self.user)
        resp = self.client.get('/api/users/api-keys/')
        self.assertEqual(resp.status_code, 200)
        items = resp.data['data']
        self.assertGreaterEqual(len(items), 1)
        for item in items:
            self.assertNotIn('key', item, '列表接口不应包含完整 key 字段')
            self.assertIn('key_prefix', item)

    def test_user_cannot_see_others_keys(self):
        """用户只能看到自己的 key"""
        ApiKey.objects.create(name='bob-key', user=self.other, tenant=self.tenant, status='active')
        self.client.force_authenticate(user=self.user)
        resp = self.client.get('/api/users/api-keys/')
        self.assertEqual(len(resp.data['data']), 0)

    def test_create_requires_name(self):
        """名称必填"""
        self.client.force_authenticate(user=self.user)
        resp = self.client.post('/api/users/api-keys/', {})
        self.assertEqual(resp.status_code, 400)


class ChangePasswordTest(TestCase):
    """修改密码与首次登录强制改密"""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="测试租户")
        self.user = User.objects.create_user(
            username="carol", password="oldpass123", role=ROLE_ADMIN, tenant=self.tenant
        )
        self.client = APIClient()

    def test_login_returns_must_change_password_flag(self):
        """登录响应包含 must_change_password 标志"""
        resp = self.client.post('/api/users/login/', {
            'username': 'carol', 'password': 'oldpass123'
        })
        self.assertEqual(resp.status_code, 200)
        self.assertIn('must_change_password', resp.data)

    def test_change_password_success(self):
        """正确旧密码可修改，并清除强制改密标志"""
        self.user.must_change_password = True
        self.user.save(update_fields=['must_change_password'])
        self.client.force_authenticate(user=self.user)
        resp = self.client.post('/api/users/change-password/', {
            'old_password': 'oldpass123', 'new_password': 'newpass456'
        })
        self.assertEqual(resp.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('newpass456'))
        self.assertFalse(self.user.must_change_password)

    def test_change_password_wrong_old(self):
        """旧密码错误拒绝修改"""
        self.client.force_authenticate(user=self.user)
        resp = self.client.post('/api/users/change-password/', {
            'old_password': 'wrongpass', 'new_password': 'newpass456'
        })
        self.assertEqual(resp.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('oldpass123'))

    def test_change_password_too_short(self):
        """新密码长度不足拒绝"""
        self.client.force_authenticate(user=self.user)
        resp = self.client.post('/api/users/change-password/', {
            'old_password': 'oldpass123', 'new_password': '123'
        })
        self.assertEqual(resp.status_code, 400)

    def test_change_password_unauthenticated(self):
        """未登录拒绝"""
        resp = self.client.post('/api/users/change-password/', {
            'old_password': 'oldpass123', 'new_password': 'newpass456'
        })
        self.assertEqual(resp.status_code, 401)
