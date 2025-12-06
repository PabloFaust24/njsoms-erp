from flask import Blueprint, request, jsonify
from models import db, User, AuditTrail
from datetime import datetime
import socket

auth = Blueprint('auth', __name__)

@auth.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    user = User.query.filter_by(username=data['username']).first()
    
    # IP verification
    client_ip = request.remote_addr
    if user and user.check_password(data['password']):
        if user.ip_allowed and user.ip_allowed != client_ip:
            return jsonify({'error': 'Unauthorized IP'}), 403
        user.last_login = datetime.now()
        db.session.add(AuditTrail(action=f"User {user.username} logged in", user_id=user.id))
        db.session.commit()
        return jsonify({'message': 'Login successful', 'user': user.username})
    return jsonify({'error': 'Invalid credentials'}), 401
