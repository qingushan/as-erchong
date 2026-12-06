/*
 * 暗黑四任务配置列表。
 * 每项结构：{ name, num, boci, role }，通过隐藏域 anhei4_config_list 保存和提交 JSON。
 * 依赖 jQuery 和 form-options.js；由 form-main.js 初始化并传入 layui layer。
 */
var anhei4ConfigList = [];
var ANHEI4_TASK_NAMES = ['委托-探险', '委托-扼守', '委托-驱离', '委托-避险', '梦魇迷境-西比尔',
    '梦魇迷境-神秘怪物', '梦魇迷境-羽化者', '梦魇迷境-雪国的野兽', '梦魇迷境-典狱长', '梦魇迷境-兔妈妈', '螺旋迷境'];

function getAnhei4RoleName(value) {
    for (var i = 0; i < ANHEI4_ROLE_OPTIONS.length; i++) {
        if (ANHEI4_ROLE_OPTIONS[i].value === String(value)) {
            return ANHEI4_ROLE_OPTIONS[i].name;
        }
    }
    return '';
}

// 旧配置的全局技能模组（如 9-1）迁移成每条任务的角色编号（如 9）。
function normalizeAnhei4Role(value) {
    var role = String(value == null ? '0' : value).split('-')[0];
    return getAnhei4RoleName(role) ? role : '0';
}

function isValidAnhei4Count(value) {
    var count = Number(value);
    return isFinite(count) && count > 0 && Math.floor(count) === count && count <= 9007199254740991;
}

// 旧缓存没有此字段时显示空列表；损坏的缓存或无效条目不会阻断表单初始化。
function initAnhei4ConfigList(data) {
    anhei4ConfigList = [];
    var legacyRole = normalizeAnhei4Role(data.anhei4_role_skill);
    $('#add_anhei4_role').val(legacyRole);
    try {
        var cachedList = JSON.parse(data.anhei4_config_list || '[]');
        if ($.isArray(cachedList)) {
            $.each(cachedList, function (index, item) {
                if (item && ANHEI4_TASK_NAMES.indexOf(item.name) !== -1 && isValidAnhei4Count(item.num)) {
                    anhei4ConfigList.push({
                        name: item.name,
                        num: String(Number(item.num)),
                        // 兼容新增轮次前保存的配置，缺少或无效时默认 1 轮。
                        boci: isValidAnhei4Count(item.boci) ? String(Number(item.boci)) : '1',
                        role: normalizeAnhei4Role(item.role == null ? legacyRole : item.role)
                    });
                }
            });
        }
    } catch (e) {
        anhei4ConfigList = [];
    }
}

function renderAnhei4List() {
    var body = $('#anhei4_config_body').empty();
    if (anhei4ConfigList.length === 0) {
        body.append('<tr><td colspan="5" style="text-align:center; color:#999; font-size:12px;">暂无计划，请上方添加</td></tr>');
    } else {
        $.each(anhei4ConfigList, function (index, item) {
            var row = $('<tr>');
            $('<td>').text(item.name).appendTo(row);
            $('<td>').text(item.num + '次').appendTo(row);
            $('<td>').text(item.boci + '轮').appendTo(row);
            $('<td>').text(getAnhei4RoleName(item.role)).appendTo(row);
            var button = $('<button type="button" class="layui-btn layui-btn-danger layui-btn-xs btn-del-anhei4" aria-label="删除配置"><i class="layui-icon layui-icon-delete"></i></button>');
            button.attr('data-index', index);
            $('<td>').css('text-align', 'center').append(button).appendTo(row);
            body.append(row);
        });
    }
    $('#input_anhei4_config_list').val(JSON.stringify(anhei4ConfigList));
}

function bindAnhei4ConfigEvents(layer) {
    $('#btn_add_anhei4_config').click(function () {
        var name = $('#add_anhei4_name').val();
        var num = $('#add_anhei4_num').val();
        var boci = $('#add_anhei4_boci').val();
        var role = $('#add_anhei4_role').val();
        if (!isValidAnhei4Count(num)) {
            layer.msg('次数必须为正整数', {icon: 5, anim: 6});
            return;
        }
        if (!isValidAnhei4Count(boci)) {
            layer.msg('轮次必须为正整数', {icon: 5, anim: 6});
            return;
        }
        if (ANHEI4_TASK_NAMES.indexOf(name) === -1) {
            layer.msg('请选择任务名称', {icon: 5, anim: 6});
            return;
        }
        if (!getAnhei4RoleName(role)) {
            layer.msg('请选择主控角色', {icon: 5, anim: 6});
            return;
        }
        anhei4ConfigList.push({name: name, num: String(Number(num)), boci: String(Number(boci)), role: role});
        renderAnhei4List();
        layer.msg('已加入计划', {icon: 1, time: 800});
    });

    $(document).on('click', '.btn-del-anhei4', function () {
        var index = $(this).data('index');
        layer.confirm('确定删除这组配置吗？', {title: '提示', btn: ['确定', '取消']}, function (confirmIndex) {
            anhei4ConfigList.splice(index, 1);
            renderAnhei4List();
            layer.close(confirmIndex);
        });
    });
}
