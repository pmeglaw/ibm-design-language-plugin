# 1.1.62 Separate hit areas for adjacent controls

The standalone CSS touch-target helper reserves at least 44 CSS pixels in each dimension on the control itself. A Chromium regression clicks both horizontal edges of two neighboring buttons in left-to-right and right-to-left layouts and checks which button activated.
