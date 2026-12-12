/* 每局轮次规则。不处理副本次数及委托手册使用轮次（包括-1）。 */
var MIN_WAVES = 1;
var MAX_WAVES = 98;
var WAVE_FIELDS = {
    jjb_boci_num: '皎皎币轮次',
    role_tupo_boci_num: '角色突破轮次',
    mihan_boci_num: '委托密函轮次'
};
var WAVE_LIST_FIELDS = {
    mod_config_list: '夜航手册',
    anhei4_config_list: '暗黑四'
};

function isValidWaveCount(value) {
    if (value == null || typeof value === 'boolean' || String(value).trim() === '') {
        return false;
    }
    var count = Number(value);
    return isFinite(count) && Math.floor(count) === count && count >= MIN_WAVES && count <= MAX_WAVES;
}

function normalizeWaveCount(value) {
    var count = Number(value);
    if (value == null || typeof value === 'boolean' || String(value).trim() === '' ||
        !isFinite(count) || Math.floor(count) !== count) {
        return String(MIN_WAVES);
    }
    return String(Math.max(MIN_WAVES, Math.min(MAX_WAVES, count)));
}

// 只修正回填副本的轮次；由正常提交保存配置，不在读取缓存时写入asdata。
function normalizeCachedWaveFields(data) {
    var changes = [];
    Object.keys(WAVE_FIELDS).forEach(function(key) {
        if (Object.prototype.hasOwnProperty.call(data, key)) {
            var previous = data[key];
            data[key] = normalizeWaveCount(previous);
            if (!isValidWaveCount(previous)) {
                changes.push(WAVE_FIELDS[key] + '已调整为' + data[key] + '轮');
            }
        }
    });
    Object.keys(WAVE_LIST_FIELDS).forEach(function(key) {
        if (!data[key]) { return; }
        try {
            var items = JSON.parse(data[key]);
            if (!Array.isArray(items)) { return; }
            items.forEach(function(item, index) {
                if (!item || typeof item !== 'object') { return; }
                var previous = item.boci;
                item.boci = normalizeWaveCount(previous);
                // 缺少旧字段默认1轮，无需弹出迁移提示。
                if (previous != null && !isValidWaveCount(previous)) {
                    changes.push(WAVE_LIST_FIELDS[key] + '第' + (index + 1) + '项已调整为' + item.boci + '轮');
                }
            });
            data[key] = JSON.stringify(items);
        } catch (e) {
            // 缓存列表解析失败仍交给原配置模块处理。
        }
    });
    return changes;
}

// 提交时拒绝不合法轮次，让用户看到并修正输入，避免静默改变新设置。
function validateWaveFields(data) {
    var keys = Object.keys(WAVE_FIELDS);
    for (var i = 0; i < keys.length; i++) {
        var key = keys[i];
        if (Object.prototype.hasOwnProperty.call(data, key) && !isValidWaveCount(data[key])) {
            return WAVE_FIELDS[key] + '必须为1～98的整数';
        }
    }
    keys = Object.keys(WAVE_LIST_FIELDS);
    for (var j = 0; j < keys.length; j++) {
        var listKey = keys[j];
        if (!data[listKey]) { continue; }
        try {
            var items = JSON.parse(data[listKey]);
            if (!Array.isArray(items)) { continue; }
            for (var k = 0; k < items.length; k++) {
                if (items[k] && !isValidWaveCount(items[k].boci)) {
                    return WAVE_LIST_FIELDS[listKey] + '第' + (k + 1) + '项轮次必须为1～98的整数';
                }
            }
        } catch (e) {
            return WAVE_LIST_FIELDS[listKey] + '配置无法解析，请重新添加计划';
        }
    }
    return '';
}
