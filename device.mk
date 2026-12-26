#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

# Novatek VisDisplay (D2)
TARGET_USES_NOVATEK_VISDISPLAY := true

# Inherit from sm8850-common
$(call inherit-product, device/xiaomi/sm8850-common/common.mk)

# Recovery
PRODUCT_PACKAGES += \
    init.recovery.myron.rc

# Audio overrides (must precede vendor makefile for first-entry-wins)
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/configs/audio/odm/backend_conf.xml:$(TARGET_COPY_OUT_ODM)/etc/backend_conf.xml \
    $(LOCAL_PATH)/configs/audio/odm/mixer_paths_canoe_mtp.xml:$(TARGET_COPY_OUT_ODM)/etc/audio/sku_canoe/mixer_paths_canoe_mtp.xml

# Get non-open-source specific aspects
$(call inherit-product, vendor/xiaomi/myron/myron-vendor.mk)

# Call miuicamera
$(call inherit-product, device/xiaomi/myron-miuicamera/device.mk)

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/configs/audio/odm/resourcemanager_canoe_mtp.xml:$(TARGET_COPY_OUT_ODM)/etc/audio/sku_canoe/resourcemanager_canoe_mtp.xml \
    $(LOCAL_PATH)/configs/audio/resourcemanager_canoe_mtp.xml:$(TARGET_COPY_OUT_VENDOR)/etc/audio/sku_canoe/resourcemanager_canoe_mtp.xml \
    $(LOCAL_PATH)/configs/audio/audio_module_config_primary.xml:$(TARGET_COPY_OUT_VENDOR)/etc/audio/audio_module_config_primary.xml \
    $(LOCAL_PATH)/configs/audio/odm/dax-default.xml:$(TARGET_COPY_OUT_ODM)/etc/dolby/dax-default.xml \
    $(LOCAL_PATH)/configs/audio/odm/dax-default.xml:$(TARGET_COPY_OUT_VENDOR)/etc/dolby/dax-default.xml

# Camera
PRODUCT_PACKAGES += \
    vendor.qti.hardware.camera.offlinecamera-V2-ndk.vendor

# Euicc
PRODUCT_PACKAGES += \
    EuiccGoogle \
    EuiccPolicy \
    EuiccPolicyXiaomi \
    init.myron.rc

# Keymint
PRODUCT_SOONG_NAMESPACES += \
    hardware/nxp/keymint/generic \
    hardware/nxp/weaver/generic

PRODUCT_PACKAGES += \
    android.hardware.security.keymint3-service.strongbox.nxp \
    android.hardware.weaver2-service.nxp

# Properties
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/configs/properties/odm_CN.prop:$(TARGET_COPY_OUT_ODM)/etc/odm_CN.prop \
    $(LOCAL_PATH)/configs/properties/odm_GL.prop:$(TARGET_COPY_OUT_ODM)/etc/odm_GL.prop \
    $(LOCAL_PATH)/configs/properties/system_ext_CN.prop:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/system_ext_CN.prop \
    $(LOCAL_PATH)/configs/properties/system_ext_GL.prop:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/system_ext_GL.prop

# Sensors
PRODUCT_PACKAGES += \
    sensors.qsh_wrapper

# USB
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/configs/usb/usb_compositions.conf:$(TARGET_COPY_OUT_ODM)/etc/usb_compositions.conf

# Soong namespaces
PRODUCT_SOONG_NAMESPACES += \
    $(LOCAL_PATH)

# Overlays
PRODUCT_PACKAGES += \
    ApertureOverlayMyron \
    FrameworksResMyron \
    MyronEuiccOverlay \
    NfcOverlayMyron \
    SettingsOverlayMyron \
    SettingsProviderOverlayMyron \
    SettingsProviderOverlayMyronCN \
    SystemUIResMyron \
    WifiOverlayMyron \
    WifiOverlayMyronCN

# Novatek D2 DQE & firmware
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/novatek/dqe/1280x2772.raw:$(TARGET_COPY_OUT_ODM)/etc/dqe/1280x2772.raw \
    $(LOCAL_PATH)/novatek/dqe/ASICPCC.xml:$(TARGET_COPY_OUT_ODM)/etc/dqe/ASICPCC.xml \
    $(LOCAL_PATH)/novatek/dqe/ASICPanel.xml:$(TARGET_COPY_OUT_ODM)/etc/dqe/ASICPanel.xml \
    $(LOCAL_PATH)/novatek/dqe/ASICScene.xml:$(TARGET_COPY_OUT_ODM)/etc/dqe/ASICScene.xml \
    $(LOCAL_PATH)/novatek/dqe/ICSelfCheckItem.xml:$(TARGET_COPY_OUT_ODM)/etc/dqe/ICSelfCheckItem.xml \
    $(LOCAL_PATH)/novatek/dqe/NvtFactoryTest.xml:$(TARGET_COPY_OUT_ODM)/etc/dqe/NvtFactoryTest.xml \
    $(LOCAL_PATH)/novatek/dqe/TouchGameInfo.xml:$(TARGET_COPY_OUT_ODM)/etc/dqe/TouchGameInfo.xml \
    $(LOCAL_PATH)/novatek/dqe/TouchGameInfo_1472x3200.xml:$(TARGET_COPY_OUT_ODM)/etc/dqe/TouchGameInfo_1472x3200.xml \
    $(LOCAL_PATH)/novatek/dqe/TouchGameInfo_1478x3200.xml:$(TARGET_COPY_OUT_ODM)/etc/dqe/TouchGameInfo_1478x3200.xml \
    $(LOCAL_PATH)/novatek/dqe/parameter_config.ini:$(TARGET_COPY_OUT_ODM)/etc/dqe/parameter_config.ini \
    $(LOCAL_PATH)/novatek/dqe/video_parameter_config.ini:$(TARGET_COPY_OUT_ODM)/etc/dqe/video_parameter_config.ini \
    $(LOCAL_PATH)/novatek/dqe/whitelist_app.json:$(TARGET_COPY_OUT_ODM)/etc/dqe/whitelist_app.json \
    $(LOCAL_PATH)/novatek/firmware/3dlut9_00000001.bin:$(TARGET_COPY_OUT_ODM)/firmware/3dlut9_00000001.bin \
    $(LOCAL_PATH)/novatek/firmware/3dlut9_00000002.bin:$(TARGET_COPY_OUT_ODM)/firmware/3dlut9_00000002.bin \
    $(LOCAL_PATH)/novatek/firmware/3dlut9_00000003.bin:$(TARGET_COPY_OUT_ODM)/firmware/3dlut9_00000003.bin \
    $(LOCAL_PATH)/novatek/firmware/3dlut9_00000004.bin:$(TARGET_COPY_OUT_ODM)/firmware/3dlut9_00000004.bin \
    $(LOCAL_PATH)/novatek/firmware/3dlut9_00000005.bin:$(TARGET_COPY_OUT_ODM)/firmware/3dlut9_00000005.bin \
    $(LOCAL_PATH)/novatek/firmware/3dlut9_00000006.bin:$(TARGET_COPY_OUT_ODM)/firmware/3dlut9_00000006.bin \
    $(LOCAL_PATH)/novatek/firmware/asic_panel.bin:$(TARGET_COPY_OUT_ODM)/firmware/asic_panel.bin \
    $(LOCAL_PATH)/novatek/firmware/asic_pcc.bin:$(TARGET_COPY_OUT_ODM)/firmware/asic_pcc.bin \
    $(LOCAL_PATH)/novatek/firmware/maincode.bin:$(TARGET_COPY_OUT_ODM)/firmware/maincode.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_00000000.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_00000000.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_00000001.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_00000001.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_00000002.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_00000002.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_00000003.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_00000003.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_00000004.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_00000004.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_00000005.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_00000005.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_00000006.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_00000006.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_00000007.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_00000007.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_00000008.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_00000008.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_00000009.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_00000009.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_02000000.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_02000000.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_03000000.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_03000000.bin \
    $(LOCAL_PATH)/novatek/firmware/nn_12000000.bin:$(TARGET_COPY_OUT_ODM)/firmware/nn_12000000.bin \
    $(LOCAL_PATH)/novatek/firmware/paneldata_0x00000032.bin:$(TARGET_COPY_OUT_ODM)/firmware/paneldata_0x00000032.bin \
    $(LOCAL_PATH)/novatek/firmware/paneldata_0x00000036.bin:$(TARGET_COPY_OUT_ODM)/firmware/paneldata_0x00000036.bin \
    $(LOCAL_PATH)/novatek/firmware/paneldata_0x00000042.bin:$(TARGET_COPY_OUT_ODM)/firmware/paneldata_0x00000042.bin \
    $(LOCAL_PATH)/novatek/firmware/paneldata_0x10000032.bin:$(TARGET_COPY_OUT_ODM)/firmware/paneldata_0x10000032.bin \
    $(LOCAL_PATH)/novatek/firmware/pq_00000000.bin:$(TARGET_COPY_OUT_ODM)/firmware/pq_00000000.bin \
    $(LOCAL_PATH)/novatek/firmware/pq_global_00000000.bin:$(TARGET_COPY_OUT_ODM)/firmware/pq_global_00000000.bin
