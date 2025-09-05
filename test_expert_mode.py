#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script for testing expert mode via API
"""

import requests
import json
import time
import sys
import io

# Fix encoding for Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

BASE_URL = "http://localhost:8000"
EMAIL = "lasqa@test.ru"
PASSWORD = "lasqa2024"

def test_expert_mode():
    print("=== Testing expert mode ===\n")
    
    # Create session
    session = requests.Session()
    
    # 1. Get CSRF token
    print("1. Getting CSRF token...")
    login_page = session.get(f"{BASE_URL}/users/login/")
    csrf_token = session.cookies.get('csrftoken')
    print(f"CSRF token: {csrf_token}")
    
    # 2. Login
    print("\n2. Logging in...")
    login_data = {
        'csrfmiddlewaretoken': csrf_token,
        'email': EMAIL,
        'password': PASSWORD
    }
    login_response = session.post(
        f"{BASE_URL}/users/login/",
        data=login_data,
        headers={'Referer': f"{BASE_URL}/users/login/"}
    )
    
    if login_response.status_code == 200 or login_response.status_code == 302:
        print("Successfully logged in")
    else:
        print(f"Login error: {login_response.status_code}")
        return
    
    # Обновляем CSRF токен
    csrf_token = session.cookies.get('csrftoken')
    
    # 3. Send first message in expert mode (dialog will be created automatically)
    print("\n3. Sending first message in expert mode...")
    print("Question: 'Want to register IP for IT activity'")
    
    first_message_data = {
        'messages': [{'role': 'user', 'content': 'Want to register IP for IT activity'}],
        'is_expert': True,
        'settings': {'max_tokens': 4096, 'temperature': 0.7}
    }
    
    first_response = session.post(
        f"{BASE_URL}/chat/send_message/",
        json=first_message_data,
        headers={
            'X-CSRFToken': csrf_token,
            'Referer': f"{BASE_URL}/chat/"
        }
    )
    
    print(f"Response status: {first_response.status_code}")
    print(f"Response headers: {first_response.headers.get('Content-Type')}")
    
    if first_response.status_code == 200:
        try:
            first_data = first_response.json()
            chat_id = first_data.get('conversation_id')
            print(f"Created dialog with ID: {chat_id}")
            print("\n--- FIRST RESPONSE (clarifying questions) ---")
            assistant_msg = first_data.get('assistant_message', first_data.get('content', ''))
            print(assistant_msg[:1000] + "..." if len(assistant_msg) > 1000 else assistant_msg)
        except json.JSONDecodeError:
            print("Error decoding JSON response")
            print("Raw response:", first_response.text[:500])
            return
    else:
        print(f"Error sending first message: {first_response.status_code}")
        print(first_response.text[:500])
        return
    
    # Ждем немного
    time.sleep(3)
    
    # 4. Send second message with clarifications
    print("\n4. Sending answers to clarifying questions...")
    print("Answer: 'I am in Moscow, will develop mobile apps, clients are Russian companies, no IP experience'")
    
    second_message_data = {
        'messages': [
            {'role': 'user', 'content': 'I am in Moscow, will develop mobile apps, clients are Russian companies, no IP experience'}
        ],
        'is_expert': True,
        'conversation_id': chat_id,
        'settings': {'max_tokens': 4096, 'temperature': 0.7}
    }
    
    second_response = session.post(
        f"{BASE_URL}/chat/send_message/",
        json=second_message_data,
        headers={
            'X-CSRFToken': csrf_token,
            'Referer': f"{BASE_URL}/chat/"
        }
    )
    
    if second_response.status_code == 200:
        second_data = second_response.json()
        print("\n--- SECOND RESPONSE (expert analysis via GPT-5) ---")
        assistant_msg = second_data.get('assistant_message', second_data.get('content', ''))
        print(assistant_msg[:1500] + "..." if len(assistant_msg) > 1500 else assistant_msg)
        
        citations = second_data.get('citations', [])
        if citations:
            print(f"\nCitations ({len(citations)} sources):")
            for i, citation in enumerate(citations[:5], 1):
                print(f"  {i}. {citation}")
    else:
        print(f"Error sending second message: {second_response.status_code}")
        print(second_response.text)
        return
    
    # 5. Send third message to test dialog continuation
    print("\n5. Testing dialog continuation...")
    print("Question: 'What tax benefits are available for IT?'")
    
    third_message_data = {
        'messages': [
            {'role': 'user', 'content': 'What tax benefits are available for IT?'}
        ],
        'is_expert': True,
        'conversation_id': chat_id,
        'settings': {'max_tokens': 4096, 'temperature': 0.7}
    }
    
    third_response = session.post(
        f"{BASE_URL}/chat/send_message/",
        json=third_message_data,
        headers={
            'X-CSRFToken': csrf_token,
            'Referer': f"{BASE_URL}/chat/"
        }
    )
    
    if third_response.status_code == 200:
        third_data = third_response.json()
        print("\n--- THIRD RESPONSE (continuation of expert analysis) ---")
        assistant_msg = third_data.get('assistant_message', third_data.get('content', ''))
        print(assistant_msg[:1000] + "..." if len(assistant_msg) > 1000 else assistant_msg)
    
    print("\n=== TEST COMPLETED ===")
    print(f"Expert dialog ID: {chat_id}")
    print("\nCheck Docker logs for details:")
    print("docker logs ai-3-web-1 --tail 100 | grep -E 'expert|processing mode|GPT-5'")

if __name__ == "__main__":
    test_expert_mode()