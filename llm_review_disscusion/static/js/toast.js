/**
 * 顶部弹窗工具，供登录、首页等页面复用。
 * 用法：showToast('登录成功', 'success', { duration: 1500, onClose: function() { location.href = '/'; } });
 *       showToast('登录失败', 'error');
 */
(function (global) {
    'use strict';

    var CONTAINER_ID = 'toast-container';
    var DEFAULT_DURATION = 2500;

    function getContainer() {
        var el = document.getElementById(CONTAINER_ID);
        if (!el) {
            el = document.createElement('div');
            el.id = CONTAINER_ID;
            el.className = 'toast-container';
            document.body.appendChild(el);
        }
        return el;
    }

    /**
     * @param {string} message - 提示文案
     * @param {'success'|'error'} type - 类型：success 绿色，error 红色
     * @param {{ duration?: number, onClose?: function }} options - duration 毫秒后自动关闭并调用 onClose
     */
    function showToast(message, type, options) {
        type = type === 'error' ? 'error' : 'success';
        options = options || {};
        var duration = typeof options.duration === 'number' ? options.duration : DEFAULT_DURATION;
        var onClose = typeof options.onClose === 'function' ? options.onClose : function () {};

        var container = getContainer();
        var box = document.createElement('div');
        box.className = 'toast-box toast--' + type;
        box.setAttribute('role', 'alert');
        box.textContent = message;
        container.appendChild(box);

        requestAnimationFrame(function () {
            box.classList.add('toast-box--visible');
        });

        var timer = setTimeout(function () {
            box.classList.remove('toast-box--visible');
            setTimeout(function () {
                if (box.parentNode) box.parentNode.removeChild(box);
                onClose();
            }, 300);
        }, duration);

        return {
            close: function () {
                clearTimeout(timer);
                box.classList.remove('toast-box--visible');
                setTimeout(function () {
                    if (box.parentNode) box.parentNode.removeChild(box);
                    onClose();
                }, 300);
            }
        };
    }

    global.showToast = showToast;
})(typeof window !== 'undefined' ? window : this);
