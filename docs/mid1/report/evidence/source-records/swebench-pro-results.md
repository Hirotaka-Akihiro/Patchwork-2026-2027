# Held-out evaluation results

## Run

| field | value |
|---|---|
| n_instances | 79 |
| evaluated | 79 |
| errors | 0 |
| wall_seconds | 614.122355 |
| code_commit | 8942ddb3fd650f8db6a2a4791fe986855e6d9d5e |

## Aggregates

| Metric | Value | 95% CI | Random baseline |
|---|---|---|---|
| file_at_1 | 0.417722 | [0.316456, 0.518987] | - |
| file_at_10 | 0.784810 | [0.696203, 0.873418] | 0.019793 |
| func_mrr | 0.393648 | [0.303059, 0.487429] | 0.010885 |
| func_map | 0.209535 | [0.158640, 0.269059] | 0.004187 |

## Errors

| instance_id | reason |
|---|---|
| (none) | 0 |

## Per-instance

| instance_id | file@1 | file@10 | func-MRR | func-MAP | m_functions | top-file |
|---|---|---|---|---|---|---|
| instance_qutebrowser__qutebrowser-01d1d1494411380d97cac14614a829d3a69cecaf-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 1.000000 | 0.033333 | 0.021746 | 3085 | qutebrowser/browser/downloads.py |
| instance_qutebrowser__qutebrowser-0833b5f6f140d04200ec91605f88704dd18e2970-v059c6fdc75567943479b23ebca7c07b5e9a7f34c | 0.000000 | 1.000000 | 0.111111 | 0.048712 | 3304 | qutebrowser/browser/webkit/webkittab.py |
| instance_qutebrowser__qutebrowser-0aa57e4f7243024fa4bba8853306691b5dbd77b3-v5149fcda2a9a6fe1d35dfed1bade1444a11ef271 | 0.000000 | 0.000000 | 0.018519 | 0.009697 | 3383 | qutebrowser/misc/sql.py |
| instance_qutebrowser__qutebrowser-0b621cb0ce2b54d3f93d8d41d8ff4257888a87e5-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 1.000000 | 0.018868 | 0.027952 | 3155 | qutebrowser/browser/hints.py |
| instance_qutebrowser__qutebrowser-0d2afd58f3d0e34af21cee7d8a3fc9d855594e9f-vnan | 0.000000 | 1.000000 | 0.250000 | 0.078057 | 3359 | qutebrowser/browser/webkit/webkittab.py |
| instance_qutebrowser__qutebrowser-0fc6d1109d041c69a68a896db87cf1b8c194cef7-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 0.000000 | 0.008929 | 0.008929 | 3082 | qutebrowser/browser/downloads.py |
| instance_qutebrowser__qutebrowser-16de05407111ddd82fa12e54389d532362489da9-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 0.000000 | 0.000000 | 0.000949 | 0.000951 | 3137 | qutebrowser/misc/crashdialog.py |
| instance_qutebrowser__qutebrowser-1943fa072ec3df5a87e18a23b0916f134c131016-vafb3e8e01b31319c66c4e666b8a3b1d8ba55db24 | 1.000000 | 1.000000 | 0.111111 | 0.120918 | 3061 | qutebrowser/mainwindow/tabbedbrowser.py |
| instance_qutebrowser__qutebrowser-1a9e74bfaf9a9db2a510dc14572d33ded6040a57-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 0.000000 | 0.071429 | 0.048195 | 3019 | qutebrowser/browser/webengine/webenginetab.py |
| instance_qutebrowser__qutebrowser-1af602b258b97aaba69d2585ed499d95e2303ac2-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 0.500000 | 0.500000 | 3252 | qutebrowser/components/readlinecommands.py |
| instance_qutebrowser__qutebrowser-21b426b6a20ec1cc5ecad770730641750699757b-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 0.000000 | 1.000000 | 0.200000 | 0.067463 | 2886 | qutebrowser/keyinput/keyutils.py |
| instance_qutebrowser__qutebrowser-233cb1cc48635130e5602549856a6fa4ab4c087f-v35616345bb8052ea303186706cec663146f0f184 | 0.000000 | 1.000000 | 0.041667 | 0.015423 | 2992 | qutebrowser/mainwindow/statusbar/bar.py |
| instance_qutebrowser__qutebrowser-2dd8966fdcf11972062c540b7a787e4d0de8d372-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 0.000000 | 1.000000 | 0.047619 | 0.019624 | 2785 | qutebrowser/config/config.py |
| instance_qutebrowser__qutebrowser-2e961080a85d660148937ee8f0f6b3445a8f2c01-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 0.000000 | 1.000000 | 0.021739 | 0.011469 | 3363 | qutebrowser/utils/version.py |
| instance_qutebrowser__qutebrowser-305e7c96d5e2fdb3b248b27dfb21042fb2b7e0b8-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 1.000000 | 0.244766 | 2966 | qutebrowser/browser/commands.py |
| instance_qutebrowser__qutebrowser-322834d0e6bf17e5661145c9f085b41215c280e8-v488d33dd1b2540b234cbb0468af6b6614941ce8f | 0.000000 | 1.000000 | 0.200000 | 0.082028 | 3344 | qutebrowser/browser/webengine/certificateerror.py |
| instance_qutebrowser__qutebrowser-34a13afd36b5e529d553892b1cd8b9d5ce8881c4-vafb3e8e01b31319c66c4e666b8a3b1d8ba55db24 | 0.000000 | 1.000000 | 0.500000 | 0.158479 | 3119 | qutebrowser/utils/qtutils.py |
| instance_qutebrowser__qutebrowser-35168ade46184d7e5b91dfa04ca42fe2abd82717-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 1.000000 | 1.000000 | 1.000000 | 0.182364 | 2827 | qutebrowser/config/config.py |
| instance_qutebrowser__qutebrowser-36ade4bba504eb96f05d32ceab9972df7eb17bcc-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 1.000000 | 1.000000 | 0.866667 | 3086 | qutebrowser/config/configtypes.py |
| instance_qutebrowser__qutebrowser-394bfaed6544c952c6b3463751abab3176ad4997-vafb3e8e01b31319c66c4e666b8a3b1d8ba55db24 | 1.000000 | 1.000000 | 0.071429 | 0.032518 | 3105 | qutebrowser/utils/version.py |
| instance_qutebrowser__qutebrowser-3d01c201b8aa54dd71d4f801b1dd12feb4c0a08a-v5fc38aaf22415ab0b70567368332beee7955b367 | 1.000000 | 1.000000 | 1.000000 | 0.858154 | 3137 | qutebrowser/utils/resources.py |
| instance_qutebrowser__qutebrowser-3e21c8214a998cb1058defd15aabb24617a76402-v5fc38aaf22415ab0b70567368332beee7955b367 | 1.000000 | 1.000000 | 0.500000 | 0.343120 | 3304 | qutebrowser/keyinput/keyutils.py |
| instance_qutebrowser__qutebrowser-3fd8e12949b8feda401930574facf09dd4180bba | 1.000000 | 1.000000 | 1.000000 | 0.309820 | 3360 | qutebrowser/mainwindow/statusbar/command.py |
| instance_qutebrowser__qutebrowser-44e64199ed38003253f0296badd4a447645067b6-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 1.000000 | 0.471498 | 3140 | qutebrowser/utils/version.py |
| instance_qutebrowser__qutebrowser-46e6839e21d9ff72abb6c5d49d5abaa5a8da8a81-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 0.333333 | 0.146319 | 3028 | qutebrowser/utils/version.py |
| instance_qutebrowser__qutebrowser-473a15f7908f2bb6d670b0e908ab34a28d8cf7e2-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 0.000000 | 0.000000 | 0.034483 | 0.022396 | 3137 | qutebrowser/browser/webengine/webenginetab.py |
| instance_qutebrowser__qutebrowser-479aa075ac79dc975e2e949e188a328e95bf78ff-vc2f56a753b62a190ddb23cd330c257b9cf560d12 | 0.000000 | 1.000000 | 0.058824 | 0.058824 | 3345 | qutebrowser/utils/version.py |
| instance_qutebrowser__qutebrowser-50efac08f623644a85441bbe02ab9347d2b71a9d-v9f8e9d96c85c85a605e382f1510bd08563afc566 | 0.000000 | 1.000000 | 0.333333 | 0.167315 | 3363 | qutebrowser/config/configtypes.py |
| instance_qutebrowser__qutebrowser-52708364b5f91e198defb022d1a5b4b3ebd9b563-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 1.000000 | 0.083333 | 0.027556 | 3225 | qutebrowser/mainwindow/prompt.py |
| instance_qutebrowser__qutebrowser-54bcdc1eefa86cc20790973d6997b60c3bba884c-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 1.000000 | 0.250000 | 0.186819 | 3101 | setup.py |
| instance_qutebrowser__qutebrowser-5cef49ff3074f9eab1da6937a141a39a20828502-v02ad04386d5238fe2d1a1be450df257370de4b6a | 0.000000 | 1.000000 | 0.025000 | 0.039400 | 3338 | qutebrowser/misc/crashsignal.py |
| instance_qutebrowser__qutebrowser-5e0d6dc1483cb3336ea0e3dcbd4fe4aa00fc1742-v5149fcda2a9a6fe1d35dfed1bade1444a11ef271 | 0.000000 | 1.000000 | 0.052632 | 0.052632 | 3291 | qutebrowser/utils/version.py |
| instance_qutebrowser__qutebrowser-5fdc83e5da6222fe61163395baaad7ae57fa2cb4-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 1.000000 | 1.000000 | 0.500000 | 0.244078 | 2920 | qutebrowser/config/configfiles.py |
| instance_qutebrowser__qutebrowser-66cfa15c372fa9e613ea5a82d3b03e4609399fb6-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 0.000000 | 0.000000 | 0.004739 | 0.002524 | 3137 | qutebrowser/browser/webengine/webenginetab.py |
| instance_qutebrowser__qutebrowser-6b320dc18662580e1313d2548fdd6231d2a97e6d-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 2768 | qutebrowser/config/configtypes.py |
| instance_qutebrowser__qutebrowser-6dd402c0d0f7665d32a74c43c5b4cf5dc8aff28d-v5fc38aaf22415ab0b70567368332beee7955b367 | 1.000000 | 1.000000 | 1.000000 | 0.500739 | 3231 | qutebrowser/components/braveadblock.py |
| instance_qutebrowser__qutebrowser-70248f256f93ed9b1984494d0a1a919ddd774892-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 1.000000 | 0.008621 | 0.005195 | 3037 | qutebrowser/browser/greasemonkey.py |
| instance_qutebrowser__qutebrowser-77c3557995704a683cdb67e2a3055f7547fa22c3-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 1.000000 | 1.000000 | 1.000000 | 0.110849 | 2766 | qutebrowser/config/configutils.py |
| instance_qutebrowser__qutebrowser-7b603dd6bf195e3e723ce08ff64a82b406e3f6b6-v9f8e9d96c85c85a605e382f1510bd08563afc566 | 0.000000 | 1.000000 | 0.250000 | 0.067776 | 3365 | qutebrowser/config/configtypes.py |
| instance_qutebrowser__qutebrowser-7f9713b20f623fc40473b7167a082d6db0f0fd40-va0fd88aac89cde702ec1ba84877234da33adce8a | 0.000000 | 1.000000 | 0.033333 | 0.012471 | 3368 | qutebrowser/utils/version.py |
| instance_qutebrowser__qutebrowser-85b867fe8d4378c8e371f055c70452f546055854-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 0.000000 | 0.001017 | 0.001612 | 3263 | qutebrowser/misc/crashdialog.py |
| instance_qutebrowser__qutebrowser-8cd06741bb56cdca49f5cdc0542da97681154315-v5149fcda2a9a6fe1d35dfed1bade1444a11ef271 | 0.000000 | 1.000000 | 0.500000 | 0.168918 | 3384 | qutebrowser/utils/version.py |
| instance_qutebrowser__qutebrowser-8d05f0282a271bfd45e614238bd1b555c58b3fc1-v35616345bb8052ea303186706cec663146f0f184 | 0.000000 | 1.000000 | 0.066667 | 0.075026 | 3015 | qutebrowser/misc/crashdialog.py |
| instance_qutebrowser__qutebrowser-8f46ba3f6dc7b18375f7aa63c48a1fe461190430-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 0.000000 | 0.000429 | 0.000831 | 3245 | qutebrowser/mainwindow/statusbar/command.py |
| instance_qutebrowser__qutebrowser-96b997802e942937e81d2b8a32d08f00d3f4bc4e-v5fc38aaf22415ab0b70567368332beee7955b367 | 0.000000 | 1.000000 | 0.001042 | 0.000928 | 3035 | qutebrowser/config/configtypes.py |
| instance_qutebrowser__qutebrowser-99029144b5109bb1b2a53964a7c129e009980cd9-va0fd88aac89cde702ec1ba84877234da33adce8a | 0.000000 | 0.000000 | 0.040000 | 0.010071 | 3387 | qutebrowser/utils/urlmatch.py |
| instance_qutebrowser__qutebrowser-996487c43e4fcc265b541f9eca1e7930e3c5cf05-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 1.000000 | 0.200000 | 0.079585 | 3229 | qutebrowser/config/websettings.py |
| instance_qutebrowser__qutebrowser-9b71c1ea67a9e7eb70dd83214d881c2031db6541-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 0.000000 | 0.000000 | 0.001104 | 0.001046 | 3137 | qutebrowser/browser/webengine/webenginetab.py |
| instance_qutebrowser__qutebrowser-9ed748effa8f3bcd804612d9291da017b514e12f-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 1.000000 | 1.000000 | 0.250000 | 0.250000 | 2775 | qutebrowser/config/configtypes.py |
| instance_qutebrowser__qutebrowser-a25e8a09873838ca9efefd36ea8a45170bbeb95c-vc2f56a753b62a190ddb23cd330c257b9cf560d12 | 0.000000 | 1.000000 | 0.125000 | 0.079970 | 3344 | qutebrowser/config/configtypes.py |
| instance_qutebrowser__qutebrowser-a84ecfb80a00f8ab7e341372560458e3f9cfffa2-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 0.000000 | 1.000000 | 0.032258 | 0.023665 | 3259 | qutebrowser/browser/commands.py |
| instance_qutebrowser__qutebrowser-bedc9f7fadf93f83d8dee95feeecb9922b6f063f-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 1.000000 | 0.314708 | 3029 | qutebrowser/utils/utils.py |
| instance_qutebrowser__qutebrowser-bf045f7ec7c27709ea3ef61cf41a24e8fdd2e7da-v059c6fdc75567943479b23ebca7c07b5e9a7f34c | 1.000000 | 1.000000 | 1.000000 | 0.546082 | 3275 | qutebrowser/browser/webengine/webenginetab.py |
| instance_qutebrowser__qutebrowser-c09e1439f145c66ee3af574386e277dd2388d094-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 0.333333 | 0.205821 | 3168 | qutebrowser/misc/guiprocess.py |
| instance_qutebrowser__qutebrowser-c0be28ebee3e1837aaf3f30ec534ccd6d038f129-v9f8e9d96c85c85a605e382f1510bd08563afc566 | 0.000000 | 0.000000 | 0.043478 | 0.058776 | 3364 | qutebrowser/utils/version.py |
| instance_qutebrowser__qutebrowser-c580ebf0801e5a3ecabc54f327498bb753c6d5f2-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 1.000000 | 0.425659 | 3231 | qutebrowser/components/hostblock.py |
| instance_qutebrowser__qutebrowser-cc360cd4a34a126274c7b51f3b63afbaf3e05a02-v5fc38aaf22415ab0b70567368332beee7955b367 | 1.000000 | 1.000000 | 1.000000 | 0.500374 | 3036 | qutebrowser/utils/utils.py |
| instance_qutebrowser__qutebrowser-cf06f4e3708f886032d4d2a30108c2fddb042d81-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 1.000000 | 0.458478 | 3169 | qutebrowser/misc/guiprocess.py |
| instance_qutebrowser__qutebrowser-de4a1c1a2839b5b49c3d4ce21d39de48d24e2091-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 1.000000 | 0.747869 | 3018 | qutebrowser/config/configinit.py |
| instance_qutebrowser__qutebrowser-deeb15d6f009b3ca0c3bd503a7cef07462bd16b4-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 2786 | qutebrowser/utils/urlutils.py |
| instance_qutebrowser__qutebrowser-e15d26630934d0b6415ed2295ac42fd570a57620-va0fd88aac89cde702ec1ba84877234da33adce8a | 1.000000 | 1.000000 | 1.000000 | 0.543478 | 3396 | qutebrowser/browser/webengine/interceptor.py |
| instance_qutebrowser__qutebrowser-e34dfc68647d087ca3175d9ad3f023c30d8c9746-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 1.000000 | 1.000000 | 1.000000 | 0.744147 | 2864 | qutebrowser/utils/urlutils.py |
| instance_qutebrowser__qutebrowser-e5340c449f23608803c286da0563b62f58ba25b0-v059c6fdc75567943479b23ebca7c07b5e9a7f34c | 1.000000 | 1.000000 | 1.000000 | 0.329626 | 3306 | qutebrowser/browser/webkit/certificateerror.py |
| instance_qutebrowser__qutebrowser-e57b6e0eeeb656eb2c84d6547d5a0a7333ecee85-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 0.500000 | 0.134410 | 3080 | qutebrowser/components/utils/blockutils.py |
| instance_qutebrowser__qutebrowser-e64622cd2df5b521342cf4a62e0d4cb8f8c9ae5a-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 1.000000 | 1.000000 | 1.000000 | 0.534483 | 2864 | qutebrowser/utils/debug.py |
| instance_qutebrowser__qutebrowser-e70f5b03187bdd40e8bf70f5f3ead840f52d1f42-v02ad04386d5238fe2d1a1be450df257370de4b6a | 1.000000 | 1.000000 | 0.076923 | 0.049323 | 3338 | qutebrowser/misc/guiprocess.py |
| instance_qutebrowser__qutebrowser-ebfe9b7aa0c4ba9d451f993e08955004aaec4345-v059c6fdc75567943479b23ebca7c07b5e9a7f34c | 1.000000 | 1.000000 | 1.000000 | 0.446388 | 3353 | qutebrowser/utils/log.py |
| instance_qutebrowser__qutebrowser-ec2dcfce9eee9f808efc17a1b99e227fc4421dea-v5149fcda2a9a6fe1d35dfed1bade1444a11ef271 | 0.000000 | 0.000000 | 0.026316 | 0.026316 | 3299 | qutebrowser/utils/log.py |
| instance_qutebrowser__qutebrowser-ed19d7f58b2664bb310c7cb6b52c5b9a06ea60b2-v059c6fdc75567943479b23ebca7c07b5e9a7f34c | 1.000000 | 1.000000 | 0.250000 | 0.067607 | 3342 | qutebrowser/config/configcommands.py |
| instance_qutebrowser__qutebrowser-ef5ba1a0360b39f9eff027fbdc57f363597c3c3b-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 0.000000 | 0.000000 | 0.013889 | 0.007898 | 3137 | qutebrowser/browser/webengine/webenginetab.py |
| instance_qutebrowser__qutebrowser-f631cd4422744160d9dcf7a0455da532ce973315-v35616345bb8052ea303186706cec663146f0f184 | 0.000000 | 0.000000 | 0.020833 | 0.008532 | 3093 | qutebrowser/misc/sql.py |
| instance_qutebrowser__qutebrowser-f7753550f2c1dcb2348e4779fd5287166754827e-v059c6fdc75567943479b23ebca7c07b5e9a7f34c | 0.000000 | 1.000000 | 0.037037 | 0.065207 | 3345 | qutebrowser/misc/crashsignal.py |
| instance_qutebrowser__qutebrowser-f8e7fea0becae25ae20606f1422068137189fe9e | 0.000000 | 0.000000 | 0.001332 | 0.001144 | 3364 | qutebrowser/browser/webengine/webview.py |
| instance_qutebrowser__qutebrowser-f91ace96223cac8161c16dd061907e138fe85111-v059c6fdc75567943479b23ebca7c07b5e9a7f34c | 1.000000 | 1.000000 | 1.000000 | 0.523408 | 3354 | qutebrowser/utils/log.py |
| instance_qutebrowser__qutebrowser-fcfa069a06ade76d91bac38127f3235c13d78eb1-v5fc38aaf22415ab0b70567368332beee7955b367 | 0.000000 | 0.000000 | 0.014286 | 0.014286 | 3077 | qutebrowser/mainwindow/prompt.py |
| instance_qutebrowser__qutebrowser-fd6790fe8c02b144ab2464f1fc8ab3d02ce3c476-v2ef375ac784985212b1805e1d0431dc8f1b3c171 | 1.000000 | 1.000000 | 1.000000 | 0.532453 | 3090 | qutebrowser/completion/models/miscmodels.py |
| instance_qutebrowser__qutebrowser-fea33d607fde83cf505b228238cf365936437a63-v9f8e9d96c85c85a605e382f1510bd08563afc566 | 0.000000 | 0.000000 | 0.055556 | 0.071256 | 3365 | qutebrowser/misc/earlyinit.py |
| instance_qutebrowser__qutebrowser-fec187c2cb53d769c2682b35ca77858a811414a8-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 0.000000 | 1.000000 | 0.333333 | 0.232749 | 2842 | qutebrowser/browser/browsertab.py |
| instance_qutebrowser__qutebrowser-ff1c025ad3210506fc76e1f604d8c8c27637d88e-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d | 0.000000 | 1.000000 | 0.500000 | 0.097719 | 2927 | qutebrowser/config/websettings.py |

## Hypotheses (H1/H2) and note
*(Appendix to the as-is tables above; the R1b ``write_results_md`` tables are
the authoritative measurement and this section only states the pre-registered
verdicts. Baseline formulas per the pre-registration *Baselines* section and
``src/patchwork/evalcorpus/metrics.py``.)*

- **(a) Run-time code commit:** ``8942ddb3fd650f8db6a2a4791fe986855e6d9d5e`` (branch ``feat/m2-generalization``). This
  is the commit the runner executed; it descends from the pre-registered eval
  anchor ``fcbd4ac`` (R1b) on the M2-generalization branch and, per Addendum B
  item 2, carries no change to any frozen M2 constant relative to the ``c118356``
  anchor (the M1 delta is the merge-collision correctness fix ``cf1ea22``, which
  does not alter any ranking decision).

- **(b) H1 (file@10 vs the analytical random baseline): MET.** The
  analytical random baseline is the per-instance mean of ``E[hit@10] = 1 - C(n-10, g) / C(n, g)`` over the 79
  instances, where ``n`` is the instance's file count at ``base_commit`` and
  ``g`` its eligible-gold-file count (``k = 10``; the general g-golds form, not
  the single-gold ``k/n`` short form). Baseline = ``0.019793``. The measured
  file@10 = ``0.784810`` with 95% CI ``[0.696203, 0.873418]``. The CI lower bound
  ``0.696203`` exceeds the baseline ``0.019793``, so H1 holds.

- **(c) H2 (function-MRR vs the analytical random baseline): MET.** The
  analytical random baseline is the per-instance mean of ``E[MRR] = (1 / C(m, r)) * sum_{j=1}^{m-r+1} (1/j) * C(m-j, r-1)`` over the 79
  instances, where ``m`` is the ranked-subgraph function-node count and ``r`` the
  gold-function count (the general r-golds form, not the single-gold
  ``H_m / m`` short form). Baseline = ``0.010885``. The measured function-MRR =
  ``0.393648`` with 95% CI ``[0.303059, 0.487429]``. The CI lower bound ``0.303059``
  exceeds the baseline ``0.010885``, so H2 holds.

- **Also (descriptive, not a pre-registered hypothesis):** function-MAP =
  ``0.209535`` (95% CI ``[0.158640, 0.269059]``) exceeds its analytical random
  baseline ``0.004187``. file@1 = ``0.417722`` (95% CI ``[0.316456, 0.518987]``) has
  **no** pre-registered analytical random baseline (none is specified for file@1),
  so no baseline comparison applies to it.

- **(d) As-is note — first retrieval results on this corpus.** These are the
  **first** M2 retrieval results on the SWE-bench Pro qutebrowser held-out corpus
  (79 instances), produced under the **frozen** M2 constants pre-registered in
  ``docs/eval/preregistration-swebench-pro.md`` (BM25F field weights name 3.0 /
  qualname 2.0 / docstring 1.0 / source 1.0; title multiplier 1.5; RRF ``k=60``;
  PPR damping 0.85; context budget 3500 tokens / 15 nodes) with **no tuning on
  this corpus** (pre-registration *Deviation policy* and Addenda A/B: the M2
  ranker files are unchanged from the ``c118356`` anchor through this run). No
  metric falls below its analytical random baseline: file@10, function-MRR, and
  function-MAP all exceed their baselines by wide margins, and no per-instance
  anomaly is present (17/79 instances have file@10 = 0, a normal distributional
  tail; the aggregate is ``0.784810``). No deviation-policy re-run is triggered.
