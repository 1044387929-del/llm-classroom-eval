/**
 * 前端公共工具，供各模板页面复用。
 * 依赖：无。使用：确保在页面脚本前加载，通过 window.AppUtils 调用。
 */
(function (global) {
    'use strict';

    var U = {};

    /** 获取当前登录 token，未登录则跳转 /login/ 并返回 null */
    U.requireAuth = function () {
        var token = localStorage.getItem('accessToken');
        if (!token) {
            global.location.href = '/login/';
            return null;
        }
        return token;
    };

    /** 安全转义 HTML，防止 XSS */
    U.escapeHtml = function (s) {
        if (s == null || s === undefined) return '';
        var div = document.createElement('div');
        div.textContent = s;
        return div.innerHTML;
    };

    /** 秒数转为 mm:ss 显示 */
    U.secToTime = function (sec) {
        var n = parseFloat(sec);
        if (isNaN(n)) n = 0;
        var m = Math.floor(n / 60);
        var s = Math.floor(n % 60);
        return (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
    };

    /** ISO 日期字符串格式化为 YYYY-MM-DD HH:mm */
    U.formatJobDate = function (isoStr) {
        if (!isoStr) return '—';
        var d = new Date(isoStr);
        if (isNaN(d.getTime())) return isoStr;
        var y = d.getFullYear();
        var m = String(d.getMonth() + 1).padStart(2, '0');
        var day = String(d.getDate()).padStart(2, '0');
        var h = String(d.getHours()).padStart(2, '0');
        var min = String(d.getMinutes()).padStart(2, '0');
        return y + '-' + m + '-' + day + ' ' + h + ':' + min;
    };

    /** 转录任务状态中文 */
    U.transcribeStatusText = function (status) {
        var map = { running: '进行中', done: '已完成', cancelled: '已取消' };
        return map[status] || status || '—';
    };

    /**
     * 根据说话人生成头像 HTML（转录发言用）
     * @param {string} speaker - 说话人标识
     * @param {Object} speakerToAvatar - { [speaker]: avatarUrl }
     */
    U.avatarBlock = function (speaker, speakerToAvatar) {
        var s = (speaker || '').trim();
        if (s && s !== 'unknown' && s !== '?' && speakerToAvatar && speakerToAvatar[s]) {
            return '<img class="utt-avatar" src="' + U.escapeHtml(speakerToAvatar[s]) + '" alt="">';
        }
        return '<span class="utt-avatar-placeholder"></span>';
    };

    /**
     * 将 utterances 渲染到 listEl（转录结果 / 精修结果列表）
     * @param {HTMLElement} listEl - <ul> 元素
     * @param {Array} utterances - [{ speaker, student_id, start, end, text }, ...]
     * @param {Object} speakerToAvatar - 说话人 -> 头像 URL
     * @param {string} [emptyMessage] - 无数据时显示，默认「未识别到发言内容」
     */
    U.renderUtterances = function (listEl, utterances, speakerToAvatar, emptyMessage) {
        if (!listEl) return;
        listEl.innerHTML = '';
        speakerToAvatar = speakerToAvatar || {};
        emptyMessage = emptyMessage || '未识别到发言内容';
        if (!utterances || !utterances.length) {
            listEl.innerHTML = '<li>' + U.escapeHtml(emptyMessage) + '</li>';
            return;
        }
        utterances.forEach(function (u, i) {
            var li = document.createElement('li');
            var start = typeof u.start === 'number' ? u.start : parseFloat(u.start) || 0;
            var end = typeof u.end === 'number' ? u.end : parseFloat(u.end) || 0;
            var speaker = u.speaker || u.student_id || '?';
            var meta = '#' + (i + 1) + ' ' + speaker + ' · ' + U.secToTime(start) + ' - ' + U.secToTime(end);
            var text = (u.text || '').replace(/</g, '&lt;');
            li.innerHTML = U.avatarBlock(speaker, speakerToAvatar) +
                '<div class="utt-body"><div class="utt-meta">' + U.escapeHtml(meta) + '</div><div class="utt-text">' + text + '</div></div>';
            listEl.appendChild(li);
        });
    };

    global.AppUtils = U;
})(typeof window !== 'undefined' ? window : this);
