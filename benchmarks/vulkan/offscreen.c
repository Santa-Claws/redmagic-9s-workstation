// One-shot test. Render four RGBA quadrants and export the linear readback buffer.
// The exec'd reader has no Vulkan state and receives a socket as fd 3.
#include "transfer.h"
#include "dispatch.h"

extern int printf(const char *, ...);
extern int fflush(void *);
extern int fork(void), dup2(int, int), close(int), waitpid(int, int *, int);
extern int execv(const char *, char *const[]);
extern void _exit(int);
extern void *mmap(void *, unsigned long, int, int, int, long);
extern int munmap(void *, unsigned long), ioctl(int, unsigned long, ...);
extern void perror(const char *);
#define TYPE(t) .sType = VK_STRUCTURE_TYPE_##t
#define TRY(x)                                                                                     \
    do {                                                                                           \
        VkResult err = (x);                                                                        \
        if (err != VK_SUCCESS) {                                                                   \
            printf("Vulkan error %d at %s\n", err, #x);                                            \
            return __LINE__;                                                                       \
        }                                                                                          \
    } while (0)
#define NEED(x)                                                                                    \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            printf("Failed: %s\n", #x);                                                            \
            return __LINE__;                                                                       \
        }                                                                                          \
    } while (0)
enum { W = 128, H = 128, BYTES = W * H * 4 };
// Linux arm64 DMA_BUF_IOCTL_SYNC, _IOW('b', 0, __u64).
static const unsigned long dma_sync = 0x40086200UL;

static int render_or_import(int fd);
static int check_pixels(int received, int invert) {
    void *map = mmap(NULL, BYTES, 1, 1, received, 0); // PROT_READ, MAP_SHARED
    if (map == (void *)-1) {
        perror("DMA-BUF mmap");
        return 1;
    }
    uint64_t flags = 1; // START | READ
    if (ioctl(received, dma_sync, &flags)) {
        perror("DMA-BUF begin");
        return 1;
    }
    const uint8_t *data = map;
    unsigned errors = 0;
    for (unsigned y = 0; y < H; y++)
        for (unsigned x = 0; x < W; x++) {
            const uint8_t *p = data + 4 * (y * W + x);
            if (p[0] != ((x >= W / 2) != invert ? 255 : 0) ||
                p[1] != ((y >= H / 2) != invert ? 255 : 0) || p[2] != (invert ? 0 : 255) ||
                p[3] != 255)
                errors++;
        }
    flags = 5; // END | READ
    if (ioctl(received, dma_sync, &flags)) {
        perror("DMA-BUF end");
        return 1;
    }
    munmap(map, BYTES);
    printf("%s: %u/%u pixels correct\n", invert ? "Vulkan reimport + invert" : "DMA-BUF reader",
           W * H - errors, W * H);
    return errors != 0;
}

static uint32_t choose(VkPhysicalDevice gpu, uint32_t bits) {
    VkPhysicalDeviceMemoryProperties m;
    vkGetPhysicalDeviceMemoryProperties(gpu, &m);
    for (uint32_t i = 0; i < m.memoryTypeCount; i++)
        if (bits & (1u << i))
            return i;
    return UINT32_MAX;
}

int read_pixels(void) {
    int received = transfer_fd(3, -1);
    NEED(received >= 0);
    close(3);
    printf("SCM_RIGHTS received DMA-BUF after exec\n");
    NEED(check_pixels(received, 0) == 0);
    extern int dup(int);
    int copy = dup(received);
    NEED(copy >= 0);
    NEED(render_or_import(copy) == 0);
    int result = check_pixels(received, 1);
    close(received);
    return result;
}

int offscreen(void) { return render_or_import(-1); }

static int render_or_import(int imported) {
    VkApplicationInfo app = {TYPE(APPLICATION_INFO), .apiVersion = VK_API_VERSION_1_3};
    VkInstanceCreateInfo ci = {TYPE(INSTANCE_CREATE_INFO), .pApplicationInfo = &app};
    VkInstance inst;
    TRY(vkCreateInstance(&ci, NULL, &inst));
    uint32_t n = 1;
    VkPhysicalDevice gpu;
    TRY(vkEnumeratePhysicalDevices(inst, &n, &gpu));
    NEED(n == 1);
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceProperties(gpu, &props);
    NEED(props.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU);
    VkQueueFamilyProperties families[32];
    n = 32;
    vkGetPhysicalDeviceQueueFamilyProperties(gpu, &n, families);
    uint32_t q = 0;
    while (q < n && !(families[q].queueFlags &
                      (imported >= 0 ? VK_QUEUE_COMPUTE_BIT : VK_QUEUE_GRAPHICS_BIT)))
        q++;
    NEED(q < n);
    float priority = 1;
    VkDeviceQueueCreateInfo queueInfo = {TYPE(DEVICE_QUEUE_CREATE_INFO), .queueFamilyIndex = q,
                                         .queueCount = 1, .pQueuePriorities = &priority};
    const char *extensions[] = {"VK_KHR_external_memory_fd", "VK_EXT_external_memory_dma_buf"};
    VkPhysicalDeviceDynamicRenderingFeatures dyn = {
        TYPE(PHYSICAL_DEVICE_DYNAMIC_RENDERING_FEATURES), .dynamicRendering = VK_TRUE};
    VkDeviceCreateInfo di = {
        TYPE(DEVICE_CREATE_INFO),        .pNext = &dyn,
        .pQueueCreateInfos = &queueInfo, .queueCreateInfoCount = 1,
        .enabledExtensionCount = 2,      .ppEnabledExtensionNames = extensions};
    VkDevice dev;
    TRY(vkCreateDevice(gpu, &di, NULL, &dev));
    VkQueue queue;
    vkGetDeviceQueue(dev, q, 0, &queue);
    const VkExternalMemoryHandleTypeFlagBits dma = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT;
    VkExternalMemoryBufferCreateInfo ext = {TYPE(EXTERNAL_MEMORY_BUFFER_CREATE_INFO),
                                            .handleTypes = dma};
    VkBufferCreateInfo bi = {TYPE(BUFFER_CREATE_INFO), .pNext = &ext, .size = BYTES,
                             .usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT |
                                      VK_BUFFER_USAGE_STORAGE_BUFFER_BIT};
    VkBuffer buf;
    TRY(vkCreateBuffer(dev, &bi, NULL, &buf));

    VkMemoryDedicatedAllocateInfo dedicated = {TYPE(MEMORY_DEDICATED_ALLOCATE_INFO), .buffer = buf};
    VkExportMemoryAllocateInfo export = {TYPE(EXPORT_MEMORY_ALLOCATE_INFO), .pNext = &dedicated,
                                         .handleTypes = dma};

    if (imported >= 0) {
        PFN_vkGetMemoryFdPropertiesKHR query =
            (PFN_vkGetMemoryFdPropertiesKHR)vkGetDeviceProcAddr(dev, "vkGetMemoryFdPropertiesKHR");
        NEED(query);
        VkMemoryFdPropertiesKHR propsFd = {TYPE(MEMORY_FD_PROPERTIES_KHR)};
        TRY(query(dev, dma, imported, &propsFd));
        VkMemoryRequirements limits;
        vkGetBufferMemoryRequirements(dev, buf, &limits);
        VkImportMemoryFdInfoKHR import = {TYPE(IMPORT_MEMORY_FD_INFO_KHR), .pNext = &dedicated,
                                          .handleType = dma, .fd = imported};
        VkMemoryAllocateInfo allocation = {
            TYPE(MEMORY_ALLOCATE_INFO), .pNext = &import, .allocationSize = limits.size,
            .memoryTypeIndex = choose(gpu, limits.memoryTypeBits & propsFd.memoryTypeBits)};
        NEED(allocation.memoryTypeIndex != UINT32_MAX);
        VkDeviceMemory shared;
        TRY(vkAllocateMemory(dev, &allocation, NULL, &shared));
        TRY(vkBindBufferMemory(dev, buf, shared, 0));
        static const uint32_t transform[] =
#include "transform.inc"
            ;
        NEED(dispatch(dev, queue, q, buf, W * H, transform, sizeof(transform), 1) == 0);
        vkDestroyBuffer(dev, buf, NULL);
        vkFreeMemory(dev, shared, NULL);
        vkDestroyDevice(dev, NULL);
        vkDestroyInstance(inst, NULL);
        return 0;
    }
    VkImageCreateInfo ii = {TYPE(IMAGE_CREATE_INFO),
                            .imageType = VK_IMAGE_TYPE_2D,
                            .format = VK_FORMAT_R8G8B8A8_UNORM,
                            .extent = {W, H, 1},
                            .mipLevels = 1,
                            .arrayLayers = 1,
                            .samples = VK_SAMPLE_COUNT_1_BIT,
                            .usage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT |
                                     VK_IMAGE_USAGE_TRANSFER_SRC_BIT};
    VkImage img;
    TRY(vkCreateImage(dev, &ii, NULL, &img));
    VkMemoryRequirements req;
    vkGetImageMemoryRequirements(dev, img, &req);
    VkMemoryAllocateInfo alloc = {TYPE(MEMORY_ALLOCATE_INFO), .allocationSize = req.size,
                                  .memoryTypeIndex = choose(gpu, req.memoryTypeBits)};
    NEED(alloc.memoryTypeIndex != UINT32_MAX);
    VkDeviceMemory imem, bmem;
    TRY(vkAllocateMemory(dev, &alloc, NULL, &imem));
    TRY(vkBindImageMemory(dev, img, imem, 0));
    VkImageSubresourceRange range = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
    VkImageViewCreateInfo vi = {TYPE(IMAGE_VIEW_CREATE_INFO), .image = img,
                                .viewType = VK_IMAGE_VIEW_TYPE_2D, .format = ii.format,
                                .subresourceRange = range};
    VkImageView view;
    TRY(vkCreateImageView(dev, &vi, NULL, &view));
    vkGetBufferMemoryRequirements(dev, buf, &req);
    alloc.pNext = &export;
    alloc.allocationSize = req.size;
    alloc.memoryTypeIndex = choose(gpu, req.memoryTypeBits);
    NEED(alloc.memoryTypeIndex != UINT32_MAX);
    TRY(vkAllocateMemory(dev, &alloc, NULL, &bmem));
    TRY(vkBindBufferMemory(dev, buf, bmem, 0));
    VkCommandPoolCreateInfo pi = {TYPE(COMMAND_POOL_CREATE_INFO), .queueFamilyIndex = q};
    VkCommandPool pool;
    TRY(vkCreateCommandPool(dev, &pi, NULL, &pool));
    VkCommandBufferAllocateInfo ai = {TYPE(COMMAND_BUFFER_ALLOCATE_INFO), .commandPool = pool,
                                      .commandBufferCount = 1};
    VkCommandBuffer cb;
    TRY(vkAllocateCommandBuffers(dev, &ai, &cb));
    VkCommandBufferBeginInfo begin = {TYPE(COMMAND_BUFFER_BEGIN_INFO)};
    TRY(vkBeginCommandBuffer(cb, &begin));
    VkImageMemoryBarrier barrier = {TYPE(IMAGE_MEMORY_BARRIER),
                                    .image = img,
                                    .subresourceRange = range,
                                    .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
                                    .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
                                    .newLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,
                                    .dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT};
    vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,
                         VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, 0, 0, NULL, 0, NULL, 1,
                         &barrier);
    VkRenderingAttachmentInfo target = {
        TYPE(RENDERING_ATTACHMENT_INFO), .imageView = view, .imageLayout = barrier.newLayout,
        .loadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE, .storeOp = VK_ATTACHMENT_STORE_OP_STORE};
    VkRenderingInfo rendering = {TYPE(RENDERING_INFO), .renderArea = {{0, 0}, {W, H}},
                                 .layerCount = 1, .colorAttachmentCount = 1,
                                 .pColorAttachments = &target};
    vkCmdBeginRendering(cb, &rendering);
    for (int y = 0; y < 2; y++)
        for (int x = 0; x < 2; x++) {
            VkClearAttachment clear = {.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT,
                                       .clearValue.color.float32 = {x, y, 1, 1}};
            VkClearRect rect = {.rect = {{x * W / 2, y * H / 2}, {W / 2, H / 2}}, .layerCount = 1};
            vkCmdClearAttachments(cb, 1, &clear, 1, &rect);
        }
    vkCmdEndRendering(cb);
    barrier.oldLayout = barrier.newLayout;
    barrier.newLayout = VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
    barrier.srcAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;
    barrier.dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT;
    vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
                         VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 0, NULL, 0, NULL, 1, &barrier);
    VkBufferImageCopy copy = {.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1},
                              .imageExtent = ii.extent};
    vkCmdCopyImageToBuffer(cb, img, barrier.newLayout, buf, 1, &copy);
    VkBufferMemoryBarrier release = {TYPE(BUFFER_MEMORY_BARRIER),
                                     .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT,
                                     .srcQueueFamilyIndex = q,
                                     .dstQueueFamilyIndex = VK_QUEUE_FAMILY_EXTERNAL,
                                     .buffer = buf,
                                     .size = VK_WHOLE_SIZE};
    vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,
                         0, 0, NULL, 1, &release, 0, NULL);
    TRY(vkEndCommandBuffer(cb));
    VkSubmitInfo submit = {TYPE(SUBMIT_INFO), .commandBufferCount = 1, .pCommandBuffers = &cb};
    TRY(vkQueueSubmit(queue, 1, &submit, VK_NULL_HANDLE));
    TRY(vkQueueWaitIdle(queue));
    PFN_vkGetMemoryFdKHR getfd = (PFN_vkGetMemoryFdKHR)vkGetDeviceProcAddr(dev, "vkGetMemoryFdKHR");
    NEED(getfd);
    VkMemoryGetFdInfoKHR fdinfo = {TYPE(MEMORY_GET_FD_INFO_KHR), .memory = bmem, .handleType = dma};
    int fd;
    TRY(getfd(dev, &fdinfo, &fd));
    NEED(fd >= 0);
    printf("Offscreen RGBA 128x128 exported from %s\n", props.deviceName);
    fflush(NULL);
    int pair[2];
    NEED(socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, pair) == 0);
    int pid = fork();
    NEED(pid >= 0);
    if (!pid) {
        close(fd);
        close(pair[0]);
        // dup2 must clear CLOEXEC even when the endpoint was allocated as 3.
        extern int dup(int);
        int endpoint = pair[1] == 3 ? dup(pair[1]) : pair[1];
        if (endpoint < 0 || dup2(endpoint, 3) < 0)
            _exit(120);
        close(endpoint);
        char *args[] = {"/tmp/compute", "reader", NULL};
        execv(args[0], args);
        _exit(121);
    }
    close(pair[1]);
    int sent = transfer_fd(pair[0], fd);
    close(pair[0]);
    close(fd);
    int status;
    NEED(waitpid(pid, &status, 0) == pid && sent == 0 && status == 0);
    vkDestroyCommandPool(dev, pool, NULL);
    vkDestroyImageView(dev, view, NULL);
    vkDestroyImage(dev, img, NULL);
    vkDestroyBuffer(dev, buf, NULL);
    vkFreeMemory(dev, imem, NULL);
    vkFreeMemory(dev, bmem, NULL);
    vkDestroyDevice(dev, NULL);
    vkDestroyInstance(inst, NULL);
    return 0;
}
