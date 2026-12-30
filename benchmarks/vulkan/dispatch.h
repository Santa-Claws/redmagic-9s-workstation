#pragma once
#include <vulkan/vulkan_core.h>

// One storage buffer, 64 words per workgroup. External buffers are acquired
// from and released to the external queue family around a single dispatch.
int dispatch(VkDevice device, VkQueue queue, uint32_t family, VkBuffer buffer, uint32_t words,
             const uint32_t *code, unsigned long codeSize, int external);
