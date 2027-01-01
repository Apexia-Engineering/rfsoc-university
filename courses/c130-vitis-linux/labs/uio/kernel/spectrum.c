// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
/*
 * The smallest useful kernel driver for the capstone's spectrum core.
 *
 *   cat /dev/spectrum > one.u64                      one run, 4096 powers of 64 bits
 *   echo 10 > /sys/bus/platform/devices/a0000000.spectrum/avg_log2
 *
 * It does what the UIO program does, in the same order, and it adds what user space cannot:
 * a handler that runs within microseconds, one owner at a time, and cleaning up by itself.
 */
#include <linux/completion.h>
#include <linux/interrupt.h>
#include <linux/io.h>
#include <linux/miscdevice.h>
#include <linux/mod_devicetable.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/platform_device.h>
#include <linux/slab.h>
#include <linux/uaccess.h>

#include "spectrum_regs.h"

#define RESULT_BYTES (SPEC_NFFT * 8)

struct spectrum {
	void __iomem *reg;
	int irq;
	u32 avg_log2;
	struct mutex lock;		/* one run at a time */
	struct completion done;
	struct miscdevice misc;
	u32 result[SPEC_NFFT * 2];
};

/* irq is the same wire as STATUS bit 1, and only the next start lowers it. So the handler cannot
 * clear the cause: it has to switch the interrupt off, or it would be called again for ever. */
static irqreturn_t spectrum_irq(int irq, void *data)
{
	struct spectrum *s = data;

	disable_irq_nosync(irq);
	complete(&s->done);
	return IRQ_HANDLED;
}

static int spectrum_run(struct spectrum *s)
{
	long left;

	reinit_completion(&s->done);
	iowrite32(s->avg_log2, s->reg + SPEC_REG_AVG_LOG2);
	iowrite32(SPEC_CTRL_START, s->reg + SPEC_REG_CTRL);
	ioread32(s->reg + SPEC_REG_STATUS);	/* the start has arrived, so the line is low again */
	enable_irq(s->irq);
	left = wait_for_completion_interruptible_timeout(&s->done, msecs_to_jiffies(3000));
	if (left <= 0) {
		disable_irq(s->irq);		/* leave it as the next run expects it */
		if (try_wait_for_completion(&s->done))
			enable_irq(s->irq);	/* it came after all, and the handler switched it off too */
		return left ? left : -ETIMEDOUT;
	}
	__ioread32_copy(s->result, s->reg + SPEC_REG_POWER, SPEC_NFFT * 2);
	return 0;
}

static ssize_t spectrum_read(struct file *f, char __user *to, size_t count, loff_t *pos)
{
	struct spectrum *s = container_of(f->private_data, struct spectrum, misc);
	ssize_t r = 0;

	if (mutex_lock_interruptible(&s->lock))
		return -ERESTARTSYS;
	if (*pos == 0)			/* a read from the start makes a new run */
		r = spectrum_run(s);
	if (!r)
		r = simple_read_from_buffer(to, count, pos, s->result, RESULT_BYTES);
	mutex_unlock(&s->lock);
	return r;
}

static const struct file_operations spectrum_fops = {
	.owner = THIS_MODULE,
	.read = spectrum_read,
	.llseek = default_llseek,
};

static ssize_t avg_log2_show(struct device *dev, struct device_attribute *a, char *text)
{
	struct spectrum *s = dev_get_drvdata(dev);

	return sysfs_emit(text, "%u\n", s->avg_log2);
}

static ssize_t avg_log2_store(struct device *dev, struct device_attribute *a, const char *text, size_t n)
{
	struct spectrum *s = dev_get_drvdata(dev);
	u32 k;

	if (kstrtou32(text, 0, &k) || k > SPEC_AVG_LOG2_MAX)
		return -EINVAL;
	s->avg_log2 = k;
	return n;
}
static DEVICE_ATTR_RW(avg_log2);

static struct attribute *spectrum_attrs[] = { &dev_attr_avg_log2.attr, NULL };
ATTRIBUTE_GROUPS(spectrum);

static void spectrum_gone(void *data)
{
	misc_deregister(data);
}

static int spectrum_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct spectrum *s = devm_kzalloc(dev, sizeof(*s), GFP_KERNEL);
	u32 id;
	int r;

	if (!s)
		return -ENOMEM;
	s->reg = devm_platform_ioremap_resource(pdev, 0);	/* reg = <...> */
	if (IS_ERR(s->reg))
		return PTR_ERR(s->reg);
	id = ioread32(s->reg + SPEC_REG_ID);
	if (id != SPEC_ID_VALUE)
		return dev_err_probe(dev, -ENODEV, "ID reads 0x%08x, not 0x%08x\n", id, SPEC_ID_VALUE);
	s->irq = platform_get_irq(pdev, 0);			/* interrupts = <...> */
	if (s->irq < 0)
		return s->irq;
	s->avg_log2 = 8;
	mutex_init(&s->lock);
	init_completion(&s->done);
	r = devm_request_irq(dev, s->irq, spectrum_irq, IRQF_NO_AUTOEN, dev_name(dev), s);
	if (r)
		return dev_err_probe(dev, r, "interrupt %d\n", s->irq);
	platform_set_drvdata(pdev, s);
	s->misc = (struct miscdevice){ .minor = MISC_DYNAMIC_MINOR, .name = "spectrum", .fops = &spectrum_fops, .parent = dev };
	r = misc_register(&s->misc);
	if (r)
		return r;
	dev_info(dev, "spectrum core ready as /dev/spectrum\n");
	return devm_add_action_or_reset(dev, spectrum_gone, &s->misc);
}

static const struct of_device_id spectrum_match[] = {
	{ .compatible = "xlnx,spectrum-core-1.0" },	/* what AMD's generator writes for this block */
	{ }
};
MODULE_DEVICE_TABLE(of, spectrum_match);

static struct platform_driver spectrum_driver = {
	.probe = spectrum_probe,
	.driver = { .name = "spectrum-core", .of_match_table = spectrum_match, .dev_groups = spectrum_groups },
};
module_platform_driver(spectrum_driver);

MODULE_DESCRIPTION("Capstone spectrum core");
MODULE_LICENSE("Dual MIT/GPL");
