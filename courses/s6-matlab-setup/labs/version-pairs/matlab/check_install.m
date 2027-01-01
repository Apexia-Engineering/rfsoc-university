% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%
% What is installed, what is licensed, and whether the two agree.
%   >> check_install
% Written from MathWorks documentation and not yet run: this lab's MATLAB
% steps are marked "tool check pending" in the lesson.

fprintf('MATLAB R%s on %s\n\n', version('-release'), computer);

% Product name as `ver` prints it, and the name the license manager uses.
products = {
    'MATLAB Coder',            'MATLAB_Coder'
    'Fixed-Point Designer',    'Fixed_Point_Toolbox'
    'Signal Processing Toolbox', 'Signal_Toolbox'
    'DSP System Toolbox',      'Signal_Blocks'
    'Simulink',                'SIMULINK'
    'HDL Coder',               'Simulink_HDL_Coder'
    'DSP HDL Toolbox',         'DSP_HDL_Toolbox'
    'SoC Blockset',            'SoC_Blockset'
    };

installed = ver;
names = string({installed.Name});
fprintf('%-28s%-12s%-12s\n', 'Product', 'installed', 'licensed');
for k = 1:size(products, 1)
    isHere = any(startsWith(names, products{k, 1}));
    hasKey = license('test', products{k, 2}) == 1;   % a license exists; it may still be in use
    fprintf('%-28s%-12s%-12s\n', products{k, 1}, yesno(isHere), yesno(hasKey));
end

fprintf('\nInstalled is about files. Licensed is about permission. You need both,\n');
fprintf('and only a real run proves it: next, run the FIR smoke test.\n');

function s = yesno(t)
if t, s = 'yes'; else, s = 'no'; end
end
