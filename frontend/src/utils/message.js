import Toastify from 'toastify-js'
import 'toastify-js/src/toastify.css'

export default function showMessage(message, state = 'error', callback_func) {
  const background_color =
    state === 'error'
      ? 'linear-gradient(to right, #ff5f6d, #ffc371)'
      : 'linear-gradient(to right, #00b09b, #96c93d)'

  Toastify({
    text: message,
    duration: 2000,
    close: true,
    gravity: 'top',
    position: 'center',
    stopOnFocus: true,
    style: { background: background_color },
    callback: function () {
      if (callback_func) callback_func()
    }
  }).showToast()
}
