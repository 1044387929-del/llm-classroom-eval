/**
 * Brand SVGs via webpack — works behind Django subpath or any publicPath.
 * Do not use raw "/images/..." in templates (breaks when not served from dev root).
 */
import kamiuMascot from './images/kamiu-mascot.svg'
import kamiuFavicon from './images/kamiu-favicon.svg'

export { kamiuMascot, kamiuFavicon }
