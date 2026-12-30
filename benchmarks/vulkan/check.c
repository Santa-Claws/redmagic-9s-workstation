// One-shot process. A positive return identifies the failed source line.
#include "dispatch.h"
#include "shader.h"
#define OK(expr) do { if ((expr) != VK_SUCCESS) return __LINE__; } while (0)
#define INFO(name) .sType = VK_STRUCTURE_TYPE_##name
enum { N = 65536 };
int dispatch(VkDevice d, VkQueue queue, uint32_t q, VkBuffer buf, uint32_t words,
             const uint32_t *code, unsigned long codeSize, int external) {
    if (!words || words % 64) return __LINE__;
    VkDescriptorSetLayoutBinding binding = {0, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, NULL};
    VkDescriptorSetLayoutCreateInfo li = {INFO(DESCRIPTOR_SET_LAYOUT_CREATE_INFO), .bindingCount=1, .pBindings=&binding};
    VkDescriptorSetLayout layout;
    OK(vkCreateDescriptorSetLayout(d,&li,NULL,&layout));
    VkDescriptorPoolSize size = {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1};
    VkDescriptorPoolCreateInfo pi = {INFO(DESCRIPTOR_POOL_CREATE_INFO),.maxSets=1,.poolSizeCount=1,.pPoolSizes=&size};
    VkDescriptorPool pool;
    OK(vkCreateDescriptorPool(d,&pi,NULL,&pool));
    VkDescriptorSetAllocateInfo si = {INFO(DESCRIPTOR_SET_ALLOCATE_INFO),.descriptorPool=pool,.descriptorSetCount=1,.pSetLayouts=&layout};
    VkDescriptorSet set;
    OK(vkAllocateDescriptorSets(d,&si,&set));
    VkDescriptorBufferInfo db = {buf,0,words*4};
    VkWriteDescriptorSet w = {INFO(WRITE_DESCRIPTOR_SET),.dstSet=set,.descriptorCount=1,
        .descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.pBufferInfo=&db};
    vkUpdateDescriptorSets(d,1,&w,0,NULL);
    VkPipelineLayoutCreateInfo pli = {INFO(PIPELINE_LAYOUT_CREATE_INFO),.setLayoutCount=1,.pSetLayouts=&layout};
    VkPipelineLayout pl;
    OK(vkCreatePipelineLayout(d,&pli,NULL,&pl));
    VkShaderModuleCreateInfo smi = {INFO(SHADER_MODULE_CREATE_INFO),.codeSize=codeSize,.pCode=code};
    VkShaderModule sm;
    OK(vkCreateShaderModule(d,&smi,NULL,&sm));
    VkComputePipelineCreateInfo ci = {INFO(COMPUTE_PIPELINE_CREATE_INFO),.layout=pl,
        .stage={INFO(PIPELINE_SHADER_STAGE_CREATE_INFO),.stage=VK_SHADER_STAGE_COMPUTE_BIT,.module=sm,.pName="main"}};
    VkPipeline pipeline;
    OK(vkCreateComputePipelines(d,VK_NULL_HANDLE,1,&ci,NULL,&pipeline));
    VkCommandPoolCreateInfo cpi = {INFO(COMMAND_POOL_CREATE_INFO),.queueFamilyIndex=q};
    VkCommandPool cp;
    OK(vkCreateCommandPool(d,&cpi,NULL,&cp));
    VkCommandBufferAllocateInfo cai = {INFO(COMMAND_BUFFER_ALLOCATE_INFO),.commandPool=cp,.commandBufferCount=1};
    VkCommandBuffer cb;
    OK(vkAllocateCommandBuffers(d,&cai,&cb));
    VkCommandBufferBeginInfo begin = {INFO(COMMAND_BUFFER_BEGIN_INFO)};
    OK(vkBeginCommandBuffer(cb,&begin));
    VkBufferMemoryBarrier ownership = {
        INFO(BUFFER_MEMORY_BARRIER), .srcQueueFamilyIndex=VK_QUEUE_FAMILY_EXTERNAL,
        .dstQueueFamilyIndex=q, .buffer=buf, .size=VK_WHOLE_SIZE,
        .dstAccessMask=VK_ACCESS_SHADER_READ_BIT|VK_ACCESS_SHADER_WRITE_BIT};
    if (external)
        vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
                             0,0,NULL,1,&ownership,0,NULL);
    vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);
    vkCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,&set,0,NULL);
    vkCmdDispatch(cb,words/64,1,1);
    VkMemoryBarrier barrier = {INFO(MEMORY_BARRIER),.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};
    vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&barrier,0,NULL,0,NULL);
    if (external) {
        ownership.srcQueueFamilyIndex=q;
        ownership.dstQueueFamilyIndex=VK_QUEUE_FAMILY_EXTERNAL;
        ownership.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT;
        ownership.dstAccessMask=0;
        vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,
                             0,0,NULL,1,&ownership,0,NULL);
    }
    OK(vkEndCommandBuffer(cb));
    VkSubmitInfo submit = {INFO(SUBMIT_INFO),.commandBufferCount=1,.pCommandBuffers=&cb};
    OK(vkQueueSubmit(queue,1,&submit,VK_NULL_HANDLE));
    OK(vkQueueWaitIdle(queue));
    vkDestroyCommandPool(d,cp,NULL);
    vkDestroyPipeline(d,pipeline,NULL);
    vkDestroyShaderModule(d,sm,NULL);
    vkDestroyPipelineLayout(d,pl,NULL);
    vkDestroyDescriptorPool(d,pool,NULL);
    vkDestroyDescriptorSetLayout(d,layout,NULL);
    return 0;
}
int verify(char *name) {
    VkInstance inst;
    VkInstanceCreateInfo ici = {INFO(INSTANCE_CREATE_INFO)};
    OK(vkCreateInstance(&ici, NULL, &inst));
    uint32_t count = 1;
    VkPhysicalDevice gpu;
    OK(vkEnumeratePhysicalDevices(inst, &count, &gpu));
    if (!count) return __LINE__;
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceProperties(gpu, &props);
    for (int i = 0; i < VK_MAX_PHYSICAL_DEVICE_NAME_SIZE; i++) name[i] = props.deviceName[i];
    if (props.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU) return __LINE__;
    VkQueueFamilyProperties families[32];
    count = 32;
    vkGetPhysicalDeviceQueueFamilyProperties(gpu, &count, families);
    uint32_t q = 0;
    while (q < count && !(families[q].queueFlags & VK_QUEUE_COMPUTE_BIT)) q++;
    if (q == count) return __LINE__;
    float priority = 1;
    VkDeviceQueueCreateInfo qi = {INFO(DEVICE_QUEUE_CREATE_INFO), .queueFamilyIndex=q,
        .queueCount=1, .pQueuePriorities=&priority};
    VkDeviceCreateInfo di = {INFO(DEVICE_CREATE_INFO), .queueCreateInfoCount=1, .pQueueCreateInfos=&qi};
    VkDevice d;
    OK(vkCreateDevice(gpu, &di, NULL, &d));
    VkQueue queue;
    vkGetDeviceQueue(d, q, 0, &queue);
    VkBufferCreateInfo bi = {INFO(BUFFER_CREATE_INFO), .size=N*4, .usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT};
    VkBuffer buf;
    OK(vkCreateBuffer(d, &bi, NULL, &buf));
    VkMemoryRequirements req;
    vkGetBufferMemoryRequirements(d, buf, &req);
    VkPhysicalDeviceMemoryProperties mem;
    vkGetPhysicalDeviceMemoryProperties(gpu, &mem);
    uint32_t idx = 0, flags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    for (;idx<mem.memoryTypeCount;idx++)
        if ((req.memoryTypeBits & (1u<<idx)) && (mem.memoryTypes[idx].propertyFlags & flags)==flags) break;
    if (idx == mem.memoryTypeCount) return __LINE__;
    VkMemoryAllocateInfo ai = {INFO(MEMORY_ALLOCATE_INFO), .allocationSize=req.size, .memoryTypeIndex=idx};
    VkDeviceMemory memory;
    OK(vkAllocateMemory(d, &ai, NULL, &memory));
    OK(vkBindBufferMemory(d, buf, memory, 0));
    OK(dispatch(d,queue,q,buf,N,shader,sizeof(shader),0));
    void *ptr;
    OK(vkMapMemory(d,memory,0,N*4,0,&ptr));
    int result = 0;
    for (uint32_t i=0; i<N; i++)
        if (((uint32_t *)ptr)[i] != i*i + 17u*i + 11u) result = __LINE__;
    vkUnmapMemory(d,memory);
    vkDestroyBuffer(d,buf,NULL);
    vkFreeMemory(d,memory,NULL);
    vkDestroyDevice(d,NULL);
    vkDestroyInstance(inst,NULL);
    return result;
}
