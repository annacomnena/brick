from flask import Blueprint, jsonify, request
from datetime import datetime
import logging

from tile_optimizer.tileopt.presets import get_tile_presets, get_weight_presets, get_scenario_presets
from tile_optimizer.web_api.models import CustomTilePreset
from tile_optimizer.web_api import db

presets_bp = Blueprint('presets', __name__, url_prefix='/api/presets')
logger = logging.getLogger(__name__)

@presets_bp.route('/', methods=['GET'])
def get_presets_route():
    """获取所有预设参数，包括自定义的"""
    try:
        static_tiles = get_tile_presets()
        custom_tiles_query = CustomTilePreset.query.order_by(CustomTilePreset.created_at.desc()).all()
        custom_tiles = {f"custom_{preset.id}": preset.to_dict() for preset in custom_tiles_query}
        all_tiles = {**custom_tiles, **static_tiles}

        return jsonify({
            'success': True,
            'data': {
                'tiles': all_tiles,
                'weights': get_weight_presets(),
                'scenarios': get_scenario_presets()
            }
        })
    except Exception as e:
        logger.error(f"获取预设参数时发生错误: {str(e)}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500

@presets_bp.route('/tile', methods=['POST'])
def add_tile_preset():
    """添加一个新的自定义砖块规格预设"""
    try:
        data = request.get_json()
        if not data or 'name' not in data or 'width' not in data or 'height' not in data:
            return jsonify({'success': False, 'error': '缺少必需参数: name, width, height'}), 400

        name = data['name']
        width = float(data['width'])
        height = float(data['height'])

        if CustomTilePreset.query.filter_by(name=name).first():
            return jsonify({'success': False, 'error': f'名称 "{name}" 已存在'}), 409

        new_preset = CustomTilePreset(name=name, width=width, height=height)
        db.session.add(new_preset)
        db.session.commit()

        return jsonify({'success': True, 'message': '预设已成功保存', 'data': new_preset.to_dict()}), 201

    except (ValueError, TypeError):
        return jsonify({'success': False, 'error': '无效的数据格式，width和height必须是数字'}), 400
    except Exception as e:
        db.session.rollback()
        logger.error(f"添加自定义砖块预设时发生错误: {str(e)}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500