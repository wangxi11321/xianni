#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
检查Milvus集合状态
"""
from pymilvus import MilvusClient, MilvusException

def main():
    client = None
    try:
        client = MilvusClient(uri="http://localhost:19530")
        
        collections = client.list_collections()
        print("Collections:", collections)
        
        for col in collections:
            try:
                stats = client.get_collection_stats(col)
                print(f"{col}: {stats.get('row_count', 'N/A')} records")
            except Exception as e:
                print(f"{col}: 获取统计失败 - {e}")
                
    except MilvusException as e:
        print(f"Milvus 连接失败: {e}")
        print("请确保 Milvus 服务已启动")
    except Exception as e:
        print(f"未知错误: {e}")
    finally:
        if client:
            try:
                client.close()
            except:
                pass

if __name__ == "__main__":
    main()