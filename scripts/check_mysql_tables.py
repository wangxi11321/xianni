#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""查看MySQL数据库xianni库的表结构 - 使用SQLAlchemy"""

from sqlalchemy import create_engine, text

# 连接配置 - 使用用户提供的凭据
DB_URL = "mysql+pymysql://root:123456@localhost/xianni?charset=utf8mb4"

def main():
    try:
        # 连接数据库
        print("正在连接MySQL...")
        engine = create_engine(DB_URL)
        
        print("="*80)
        print("连接成功！")
        print("="*80)
        
        with engine.connect() as conn:
            # 1. 查看所有表
            result = conn.execute(text("SHOW TABLES"))
            tables = result.fetchall()
            print(f"\n数据库中的表：")
            table_names = []
            for table in tables:
                table_name = table[0]
                table_names.append(table_name)
                print(f"  - {table_name}")
            
            # 2. 查看每个表的结构
            for table_name in table_names:
                print(f"\n" + "="*80)
                print(f"表结构：{table_name}")
                print("="*80)
                
                result = conn.execute(text(f"DESCRIBE {table_name}"))
                columns = result.fetchall()
                print(f"\n字段：")
                for col in columns:
                    field = col[0]
                    type_ = col[1]
                    null = "NULL" if col[2] == "YES" else "NOT NULL"
                    key = col[3] if col[3] else ""
                    print(f"  {field:20} {type_:25} {null:10} {key}")
                
                # 3. 查看前几条数据
                print(f"\n数据示例：")
                try:
                    result = conn.execute(text(f"SELECT * FROM {table_name} LIMIT 5"))
                    rows = result.fetchall()
                    if rows:
                        # 获取列名
                        result = conn.execute(text(f"DESCRIBE {table_name}"))
                        col_names = [col[0] for col in result.fetchall()]
                        
                        for row in rows:
                            # 格式化输出
                            row_dict = dict(zip(col_names, row))
                            print(f"  {row_dict}")
                    else:
                        print("  (空表)")
                except Exception as e:
                    print(f"  (查询数据失败：{e})")
        
        print("\n" + "="*80)
        print("完成！")
        print("="*80)
        
    except Exception as e:
        print(f"连接失败：{e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
