# status_server_test.py

import unittest

import grpc
from chat.server.proto.status_pb2 import GetChatServerReq, LoginReq
from chat.server.proto.status_pb2_grpc import StatusServiceStub

from test_define import *


class StatusServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 初始化配置解析器
        cls.config: configparser.ConfigParser = read_config()

        # 读取所有聊天服务器地址
        cls.chat_servers = get_chat_servers(cls.config)

        # 初始化 grpc 客户端
        status_server_host = cls.config['StatusServer']['Host']
        status_server_port = cls.config['StatusServer']['Port']
        channel = grpc.insecure_channel(
            f'{status_server_host}:{status_server_port}')
        cls.client = StatusServiceStub(channel)

        # 创建 redis 连接
        cls.redis: redis.Redis = connect_redis(cls.config)

    @classmethod
    def tearDownClass(cls):
        pass

    def test_GetChatServer(self):
        uid = 12345

        # 清理 token 数据
        self.redis.delete(f'{RedisKey.kUserTokenPrefix.value}{uid}')

        self.redis.hset(RedisKey.kLoginCount.value, "ChatServer1", 0)
        self.redis.hset(RedisKey.kLoginCount.value, "ChatServer2", 0)

        request = GetChatServerReq(uid=uid)
        response = self.client.GetChatServer(request, timeout=RPC_TIMEOUT_S)
        self.assertEqual(response.error, ErrorCode.kSuccess.value)
        self.assertIn([response.host, response.port], self.chat_servers.values())
        self.assertEqual(response.token, decode_redis(self.redis.get(f'{RedisKey.kUserTokenPrefix.value}{uid}')))

        self.redis.hset(RedisKey.kLoginCount.value, "ChatServer1", 0)
        self.redis.hset(RedisKey.kLoginCount.value, "ChatServer2", 1)
        response = self.client.GetChatServer(request, timeout=RPC_TIMEOUT_S)
        self.assertEqual(response.error, ErrorCode.kSuccess.value)
        self.assertEqual([response.host, response.port], self.chat_servers["ChatServer1"])
        self.assertEqual(response.token, decode_redis(self.redis.get(f'{RedisKey.kUserTokenPrefix.value}{uid}')))

        self.redis.hset(RedisKey.kLoginCount.value, "ChatServer1", 1)
        self.redis.hset(RedisKey.kLoginCount.value, "ChatServer2", 0)
        response = self.client.GetChatServer(request, timeout=RPC_TIMEOUT_S)
        self.assertEqual(response.error, ErrorCode.kSuccess.value)
        self.assertEqual([response.host, response.port], self.chat_servers["ChatServer2"])
        self.assertEqual(response.token, decode_redis(self.redis.get(f'{RedisKey.kUserTokenPrefix.value}{uid}')))

    def test_Login(self):
        uid = 1234567

        # 清理 redis 数据
        self.redis.delete(f'{RedisKey.kUserTokenPrefix.value}{uid}')

        # 无效的 uid
        request = LoginReq(uid=uid, token='token')
        response = self.client.Login(request, timeout=RPC_TIMEOUT_S)
        self.assertEqual(response.error, ErrorCode.kUidInvalid.value)

        # 分配聊天服务器获取 token
        request = GetChatServerReq(uid=uid)
        response = self.client.GetChatServer(request, timeout=RPC_TIMEOUT_S)
        self.assertEqual(response.error, ErrorCode.kSuccess.value)
        self.assertIn([response.host, response.port], self.chat_servers.values())
        token = response.token

        # 无效的 token
        request = LoginReq(uid=uid, token='token')
        response = self.client.Login(request, timeout=RPC_TIMEOUT_S)
        self.assertEqual(response.error, ErrorCode.kTokenInvalid.value)

        # 登录成功
        request = LoginReq(uid=uid, token=token)
        response = self.client.Login(request, timeout=RPC_TIMEOUT_S)
        self.assertEqual(response.error, ErrorCode.kSuccess.value)
        self.assertEqual(response.token, token)
        self.assertEqual(response.uid, uid)


if __name__ == '__main__':
    unittest.main()
