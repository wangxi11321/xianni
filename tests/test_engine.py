#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试世界引擎"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from world_engine import WorldRuntimeEngine

print('Initializing World Engine...')
engine = WorldRuntimeEngine()

print('\n=== World State ===')
print(engine.world_manager.get_world_state())

print('\n=== Characters from Database ===')
chars = engine.world_manager.db.query_all_characters()
for name in list(chars.keys())[:5]:
    print('  -', name)

print('\n=== NPC States ===')
for npc, state in engine.world_manager.npc_states.items():
    print('  {}: {}, {}'.format(npc, state['emotion'], state['relationship_with_user']))

print('\n=== Test Character Query ===')
char_info = engine.world_manager.query_character_info('王林')
if char_info:
    print('Found:', char_info.get('name', ''))
    print('Alias:', char_info.get('alias', ''))
    print('Relation:', char_info.get('relation_to_wanglin', ''))
