"""Reviewed Soong module block and raw manifest SHA-256, then stock dependency set."""
PINS = {
    "public": (
        ("af7455ec376ecf261f76aaf9a44cd49bf1eb7a1cfa5da5a6cfa4f3628886776b",
         "440f4d0bc1e8cf1eb998f79151ea0b386fdd75b6e6e15c3f4ac7c7a346b1e3b8"),
        ("20220aa5b3acf0e50b0f7b242d204670b61bb79c7334ebb6a0815048ee5de5dc",
         "20287c152a6428cc51694791456eee30e2ecef11e7faeabd760a28f148fabc09"),
    ),
    "system": (
        ("aa9bc3cdc97b4f7a47ddd04d64fdaabb914a7824f5ff3d905fbf1ce2dc7269d9",
         "4fd3dcbe3f67ca3b97448f1d38f751cf97f1f948538067b4a701c4003910acda"),
        ("537d585314e33998c11fc83085b1ec193c16d7439b4cf142abc99a118dd7b8f4",
         "7d12aa0258d982bd5489c3f73b738ae03a1d47227b3ab98dc42d7977539ff07d"),
    ),
    "module-lib": (
        ("a7b7eb01cb340fb724f30bc0bd44b0425b77be1d60d34f27ae76f0e839b0652c",
         "1b9dd3b42b7a9434c12fc1123b0c44549963d8c3bc6dc71ffe8db87112495e36"),
        ("7a9006d51248d26f6033d805703e84861de9b7c7bc03e802420e099c7ce29035",
         "aee568f87cffae6efe1daa8e2c53418513a879a5aed364aea6b5c63a5f058098"),
    ),
    "test": (
        ("2953882465aee13452d1b74596bbb330b411b29981a5502a5856a6addd724109",
         "ef8ce94487553e98ab65db7b95411a37b49d1ff2dc3c89e27d261bcd6d34e13d"),
        ("6ae855b325c8183fa24b23852c62344cc771130c03b6d69d96a7520f817b8740",
         "fe0cb3a83600f363b2bc8ab1ede0246c91590a6d7ee3fb2dfacf789e8d65896e"),
    ),
}
STOCK = "8eef4905df5461d2386a4750606fe667d86ddd0024f40686fbfe6a658b85096b"
SOURCE = "3f5beba13032403c7138fbfe74ef8396c14ab52c5d0e1a6bf13a8aaae48aad48"

# Companion only. No GmsCompatLib dependency or AIDL generator changes.
STANDALONE = {
    "public": (
        "3eb78dbe92d5cada62701f7a6aa90e28405e783187905e2f823d6c7aac036fdc",
        "dbb3838bb44b5363c193d092216025713f779ec535fadb629bc874cc0076dd06",
    ),
    "system": (
        "88c3db370cd25bae9bdb5ae3a8fb4e100bac9508a99f4c1c56ef3a336210b053",
        "002aff315d4613d0af7dd57107dd5c3379736c17f5826320372b3e88da54dda1",
    ),
    "module-lib": (
        "0dd6a4d79c948b41b959761ddeaae982ad172d6f5133d4439df0b26910101e42",
        "7248c6b644e698bf15b78bf20c8bc1ac859544cd5dcd2c2817be16f54502732c",
    ),
    "test": (
        "db988e4872a7a07623f99b2d2c3d97e4ddc224a555c382af6a7b65c5865802fc",
        "098f2aff8a6b3de923f919e62fe2fc923a5bec1c51426e5f1272c1b1e5e44086",
    ),
}

# Framework-only layer from the disabled SDK joint build.
JOINT = {
    "public": ("b763e8a79e5f3b7032470186f7e1f2bfa2be676a0b61ce3626158e1fd35c05e9",
               "eff05a085016804978abedf5535c9894a970709b06b53696f94af2dd85d83d88"),
    "system": ("99efcdf782b60697d359458f5303e3cece126d88f787f7f3936413ef53243c55",
               "ba208d8f0fac6945b9189e5c08471e3deac042cf272676c569ed70b60e5052ce"),
    "module-lib": ("4a56d2eeb3c3cba20283d4a940dd8eeba65785aa2ad7da00586a5874f06a001f",
               "15012427ef070238f70c278a4ae9315fe246eb1bdf26e7fa7cb19326a062bebb"),
    "test": ("e7edb627f6adc2dc369b4f55fd5cd4910e6c9e2e6e48ca6d1b3aeaf41645f36a",
               "b6abdb7ab30c2c1b2b87e91ed95139189646e51de1fc4981134104d64d7a907e"),
}
