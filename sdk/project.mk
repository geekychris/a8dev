# Shared build rules for Atari 8-bit projects in this repo (cc65).
#
# A project Makefile is just:
#
#   NAME := mygame
#   include ../../sdk/project.mk
#
# Layout:
#   src/*.c src/*.s   -> compiled (cc65 -O, target atari) and linked
#   sdk/src/*.c *.s   -> build/a8sdk.lib (a program links only what it uses)
#   sdk/vendor/retro-cores/6502/src (the shared 6502 core: maths, random
#                        numbers; git subtree of geekychris/retro-cores, see
#                        sdk/README.md) -> the same library, minus CORE_SKIP
#
# Outputs:  build/<NAME>.xex   Atari executable (load with the emulator / DOS)
#           build/<NAME>.map   ld65 map (segments, symbols)
#           build/<NAME>.lbl   VICE-style labels (./a8 symbols, emu_break("func"))
#           build/<NAME>.dbg   ld65 debug info (source lines)
#
# Memory map: sdk/cfg/a8.cfg (code $2000-$8FFF, stack $9000, PMG $9800,
# screen $A000-$BFFF). The link fails when MAIN overflows; we also check that
# LOWBSS/LOWCODE/LOWDATA (the 130XE bank helpers and buffers) end below the
# $4000 bank window.
#
# Overridable: OPT (default -Oirs), CFG (linker config), EXTRA_CFLAGS,
#   EXTRA_ASFLAGS, EXTRA_LDFLAGS, EXTRA_OBJS, RELEASE=1 (no harness log: a8_log
#   compiles away), DEBUG=1 (-O0; -g is always on:
#   it only adds symbols to the .lbl/.dbg), A8_NO_LOG=1
#   (compile a8_log calls out), START (load address, default $2000)
#
# Run via bin/a8-make (or ./a8 build), which supplies the toolchain.

ifndef NAME
$(error set NAME before including project.mk)
endif

SDK_DIR := $(patsubst %/,%,$(dir $(lastword $(MAKEFILE_LIST))))
RC_DIR  := $(SDK_DIR)/vendor/retro-cores
CORE_DIR := $(RC_DIR)/6502
# Modules of the core that a8dev does not take: none. (mul.s has the multiplies;
# its 2 KB tables need the MULTAB segment of the linker config, sdk/cfg/a8.cfg.)
CORE_SKIP :=

CC65_TARGET ?= atari
CFG     ?= $(SDK_DIR)/cfg/a8.cfg
SRC_DIR ?= src
BUILD   ?= build
OBJDIR  := $(BUILD)/obj

ifeq ($(DEBUG),1)
OPT ?= -O0 -g
else
OPT ?= -Oirs -g
endif

DEFS    := $(if $(filter 1,$(A8_NO_LOG)),-DA8_NO_LOG) $(if $(filter 1,$(RELEASE)),-DA8_RELEASE)
CFLAGS   = -t $(CC65_TARGET) $(OPT) -I$(SRC_DIR) $(addprefix -I,$(EXTRA_SRC_DIRS)) -I$(SDK_DIR)/include -I$(CORE_DIR)/include -I$(RC_DIR)/include $(DEFS) $(EXTRA_CFLAGS)
ASFLAGS  = -t $(CC65_TARGET) -g -I$(SRC_DIR) -I$(SDK_DIR)/include -I$(CORE_DIR)/include -I$(RC_DIR)/include $(EXTRA_ASFLAGS)
LDFLAGS  = -t $(CC65_TARGET) -C $(CFG) $(if $(START),--start-addr $(START)) \
           -m $(BUILD)/$(NAME).map -Ln $(BUILD)/$(NAME).lbl -Wl --dbgfile,$(BUILD)/$(NAME).dbg $(EXTRA_LDFLAGS)

SRCS     := $(wildcard $(SRC_DIR)/*.c) $(wildcard $(SRC_DIR)/*.s)
SDK_SRCS := $(wildcard $(SDK_DIR)/src/*.c) $(wildcard $(SDK_DIR)/src/*.s)
CORE_ALL := $(wildcard $(CORE_DIR)/src/*.c) $(wildcard $(CORE_DIR)/src/*.s)
ifeq ($(CORE_ALL),)
$(error $(CORE_DIR)/src is empty: the vendored retro-cores subtree is missing)
endif
CORE_SRCS := $(filter-out $(addprefix %/,$(CORE_SKIP)),$(CORE_ALL))
SDK_DUPS := $(filter $(notdir $(SDK_SRCS)),$(notdir $(CORE_SRCS)))
ifneq ($(SDK_DUPS),)
$(error in both sdk/src and $(CORE_DIR)/src: $(SDK_DUPS))
endif
X_SRCS   := $(foreach d,$(EXTRA_SRC_DIRS),$(wildcard $(d)/*.c) $(wildcard $(d)/*.s))
OBJS     := $(patsubst $(SRC_DIR)/%,$(OBJDIR)/%.o,$(SRCS)) $(addprefix $(OBJDIR)/x/,$(addsuffix .o,$(notdir $(X_SRCS)))) $(EXTRA_OBJS)
vpath %.c $(EXTRA_SRC_DIRS)
vpath %.s $(EXTRA_SRC_DIRS)
# One object directory (build/obj/sdk) and one library for both, C modules then asm, in
# the order one $(wildcard) of a single directory lists them: ld65 places library modules
# in library order, so every game keeps the layout it had when the core lived in sdk/src.
# That order is the host make's: GNU make 4 (the toolchain image) sorts by strcmp
# ("fix16.c" before "fix16_atan.c"), macOS make 3.81 puts "_" before "." (tell-tale: how
# it lists the core's fix16*.c). Sort by name, "_" mapped below "." for the latter.
RC_US_FIRST := $(filter fix16_%,$(firstword $(notdir $(wildcard $(CORE_DIR)/src/fix16*.c))))
rc_order  = $(if $(RC_US_FIRST),$(subst !,_,$(sort $(subst _,!,$(1)))),$(sort $(1)))
SDK_ORDER := $(call rc_order,$(notdir $(filter %.c,$(SDK_SRCS) $(CORE_SRCS)))) \
             $(call rc_order,$(notdir $(filter %.s,$(SDK_SRCS) $(CORE_SRCS))))
ifneq ($(words $(SDK_ORDER)),$(words $(SDK_SRCS) $(CORE_SRCS)))
$(error sdk/project.mk: module order lost a file)
endif
SDK_OBJS := $(addprefix $(OBJDIR)/sdk/,$(addsuffix .o,$(SDK_ORDER)))
SDK_LIB  := $(BUILD)/a8sdk.lib
OUT      := $(BUILD)/$(NAME).xex

# build/flags: the compile flags of the last build. When they change
# (RELEASE=1, DEBUG=1, OPT, A8_NO_LOG...) the objects and the SDK library are
# deleted, so everything is rebuilt with the new flags. (Content, not mtime:
# Docker's VM clock and the host's disagree by a few ms.)
FLAGS_STAMP := $(BUILD)/flags
FLAGS_NOW   := $(CFLAGS) | $(ASFLAGS) | $(CC65_TARGET)
$(shell mkdir -p $(BUILD); if [ "$$(cat $(FLAGS_STAMP) 2>/dev/null)" != '$(FLAGS_NOW)' ]; then rm -rf $(OBJDIR) $(BUILD)/a8sdk.lib $(BUILD)/*.xex; printf '%s' '$(FLAGS_NOW)' > $(FLAGS_STAMP); fi)

.DEFAULT_GOAL := all
all: $(OUT)
	@echo "built $(OUT) ($$(wc -c < $(OUT) | tr -d ' ') bytes)"

$(OBJDIR) $(OBJDIR)/sdk $(OBJDIR)/x:
	mkdir -p $@

$(SDK_LIB): $(SDK_OBJS)
	rm -f $@
	ar65 a $@ $(SDK_OBJS)

# cc65 2.18 (e.g. a distro/Homebrew one with A8_NATIVE=1) wants the INIT
# segment as rw data; 2.19+ as bss. Link with a copy fixed for the version.
CC65_OLD := $(shell cc65 --version 2>&1 | grep -c 'V2\.1[0-8]')
LINK_CFG := $(if $(filter 1,$(CC65_OLD)),$(BUILD)/link.cfg,$(CFG))
$(BUILD)/link.cfg: $(CFG) | $(OBJDIR)
	sed -e 's/^\( *INIT: .*\)type = bss, define = yes,/\1type = rw,/' $< > $@

$(OUT): $(OBJS) $(SDK_LIB) $(LINK_CFG)
	cl65 $(subst -C $(CFG),-C $(LINK_CFG),$(LDFLAGS)) -o $@ $(OBJS) $(SDK_LIB)
	@# LOWBSS/LOWCODE/LOWDATA must end below the 130XE bank window ($4000).
	@m=$(BUILD)/$(NAME).map; \
	 for s in LOWBSS LOWCODE LOWDATA; do \
	   e=$$(awk -v s=$$s '$$1 == s && $$3 ~ /^[0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F]$$/ {print $$3; exit}' $$m); \
	   if [ -n "$$e" ] && [ $$((0x$$e)) -ge $$((0x4000)) ]; then \
	     echo "error: $(NAME): $$s ends at \$$$$e, inside the 130XE bank window (\$$4000-\$$7FFF); make the program's start smaller"; \
	     rm -f $@; exit 1; fi; done

# every object depends on all headers: simple and safe for small projects
HDRS := $(wildcard $(SRC_DIR)/*.h) $(foreach d,$(EXTRA_SRC_DIRS),$(wildcard $(d)/*.h)) $(wildcard $(SDK_DIR)/include/*.h) $(wildcard $(SDK_DIR)/src/*.h) \
        $(wildcard $(CORE_DIR)/include/*.h) $(wildcard $(CORE_DIR)/src/*.h) $(wildcard $(RC_DIR)/include/*.h)

# C is compiled in two steps, with the asm in build/: given -c on a .c file, cc65 2.18's cl65
# writes its temporary <name>.s beside the source and deletes it, and with it a hand-written
# <name>.s (rotoball's floor.s, a8_3d's a3d_line.s).
$(OBJDIR)/%.c.o: $(SRC_DIR)/%.c $(HDRS) | $(OBJDIR)
	cl65 $(CFLAGS) -S -o $(@:.o=.s) $<
	cl65 $(CFLAGS) -c --listing $(OBJDIR)/$*.lst -o $@ $(@:.o=.s)

$(OBJDIR)/%.s.o: $(SRC_DIR)/%.s | $(OBJDIR)
	ca65 $(ASFLAGS) -o $@ $<

$(OBJDIR)/x/%.c.o: %.c $(HDRS) | $(OBJDIR)/x
	cl65 $(CFLAGS) -S -o $(@:.o=.s) $<
	cl65 $(CFLAGS) -c -o $@ $(@:.o=.s)

$(OBJDIR)/x/%.s.o: %.s | $(OBJDIR)/x
	ca65 $(ASFLAGS) $(addprefix -I,$(EXTRA_SRC_DIRS)) -o $@ $<

$(OBJDIR)/sdk/%.c.o: $(SDK_DIR)/src/%.c $(HDRS) | $(OBJDIR)/sdk
	cl65 $(CFLAGS) -S -o $(@:.o=.s) $<
	cl65 $(CFLAGS) -c -o $@ $(@:.o=.s)

$(OBJDIR)/sdk/%.s.o: $(SDK_DIR)/src/%.s | $(OBJDIR)/sdk
	ca65 $(ASFLAGS) -o $@ $<

# the vendored core's modules (same object directory: the names never clash, SDK_DUPS).
# The core's include directory comes first, so a game's own header of the same name
# (spectral_keep's fixmath.h) does not replace the core's.
$(OBJDIR)/sdk/%.c.o: $(CORE_DIR)/src/%.c $(HDRS) | $(OBJDIR)/sdk
	cl65 -I$(CORE_DIR)/include $(CFLAGS) -S -o $(@:.o=.s) $<
	cl65 -I$(CORE_DIR)/include $(CFLAGS) -c -o $@ $(@:.o=.s)

$(OBJDIR)/sdk/%.s.o: $(CORE_DIR)/src/%.s | $(OBJDIR)/sdk
	ca65 -I$(CORE_DIR)/include $(ASFLAGS) -o $@ $<

clean:
	rm -rf $(BUILD)

.PHONY: all clean
