PRODUCT = news
PLATFORMS += adam
PLATFORMS += apple2
PLATFORMS += atari
PLATFORMS += c16
PLATFORMS += c64
PLATFORMS += coco
# msdos must be built with the make-exp script (FujiNet-RS232 / fujinet-lib-experimental):
#   ./make-exp msdos
#PLATFORMS += msdos
PLATFORMS += vic20

# You can run 'make <platform>' to build for a specific platform,
# or 'make <platform>/<target>' for a platform-specific target.
# Example shortcuts:
#   make coco        → build for coco
#   make apple2/disk → build the 'disk' target for apple2

# SRC_DIRS may use the literal %PLATFORM% token.
# It expands to the chosen PLATFORM plus any of its combos.
SRC_DIRS = src src/%PLATFORM%

# FUJINET_LIB can be
# - a version number such as 4.7.6
# - a directory which contains the libs for each platform
# - a zip file with an archived fujinet-lib
# - a URL to a git repo
# - empty which will use whatever is the latest
# - undefined, no fujinet-lib will be used
FUJINET_LIB = 4.10.0
# The C64 needs 5.1.1 or later for what came after FujiNet firmware 1.6.1: see src/c64/network.c
ifeq ($(PLATFORM),c64)
FUJINET_LIB = 5.1.1
# It says so in fujinet-version.h, and the makefiles would do it again
override FUJINET_LIB_VERSION =
endif

# Some platforms don’t use FUJINET_LIB; set this to allow builds to continue
# even if the library isn’t present.
FUJINET_LIB_OPTIONAL = 1

# HIRESTXT_LIB can be
# - a version number such as 0.5.0.3
#   (0.5.1.7+ defaults to the no-VT52 build; append +vt52 for the full one)
# - a directory which contains the built library
# - a URL to a git repo
# - empty which will use whatever is the latest
# - undefined, no hirestxt-mod will be used
# Only used for coco/dragon builds.
HIRESTXT_LIB =

# Define extra dirs ("combos") that expand with a platform.
# Format: platform+=combo1,combo2
PLATFORM_COMBOS = \
  c64+=bitmap,bitmap/cc65,bitmap/cc65/packed \
  atari+=bitmap,bitmap/cc65,bitmap/cc65/packed \
  apple2+=bitmap,bitmap/cc65,bitmap/cc65/serif \
  atari-pas+=atari \
  atarixe+=atari \
  msxrom+=msx \
  msxdos+=msx

include makefiles/toplevel-rules.mk

########################################
# Common things

CFLAGS = -DBUILD_$(PLATFORM_UC)
CFLAGS_EXTRA_CC65 = -Os
CFLAGS_EXTRA_Z88DK = -Os

########################################
# VIC-20 customization

LDFLAGS_EXTRA_VIC20 = -C src/vic20/cart.cfg

########################################
# CoCo customization

# There are four programs on the disk. newsload runs one of these, with proportional fonts:
#   news3.bin   for the CoCo 3
#   news2.bin   for a CoCo 1 or 2 with 64K
#   news32.bin  for a CoCo 1 or 2 with 32K
# They are made by building this platform again, with PRODUCT=news3 and so on. The fourth is
# news.bin, the text client, which can be started with LOADM"NEWS":EXEC.
NEWS_BITMAP = news3 news2 news32
COCO_BITMAP = $(filter $(NEWS_BITMAP),$(PRODUCT))
ifneq ($(COCO_BITMAP),)
COCO_DIRS_news3 = src/coco3 src/bitmap/cmoc/packed
COCO_DIRS_news2 = src/coco2 src/coco2/ram64 src/bitmap/cmoc/serif
COCO_DIRS_news32 = src/coco2 src/coco2/ram32
SRC_DIRS = src/bitmap src/bitmap/cmoc $(COCO_DIRS_$(PRODUCT))
# Only the text client needs this, and looking for its latest version takes a request to GitHub
HIRESTXT_LIB = __UNDEFINED__
# They never go back to BASIC, so they can take the memory and the stack that BASIC had.
# news32 has its screen below it, and the news above.
NEWS32_END = 6D00
LDFLAGS_EXTRA_COCO = $(if $(filter news32,$(PRODUCT)),--org=1E00 --limit=$(NEWS32_END),$(if $(filter news3,$(PRODUCT)),--org=0E00 --limit=7D00,--org=0E00 --limit=7C00))
CFLAGS_EXTRA_COCO = --initial-s=7FFF
else
LDFLAGS_EXTRA_COCO = --org=2200 --limit=7E00

NEWSLOAD_COCO = src/coco/newsload/newsload.c
NEWSLOAD_BIN = r2r/coco/newsload.bin
NEWS_BITMAP_BINS = $(NEWS_BITMAP:%=r2r/coco/%.bin)
DISK_EXTRA_DEPS_COCO := src/coco/basic/autoexec.bas $(NEWSLOAD_BIN) $(NEWS_BITMAP_BINS)

$(NEWSLOAD_BIN):: $(NEWSLOAD_COCO) | $(R2R_PD)
	cmoc -o $@ $<

$(NEWS_BITMAP_BINS): r2r/coco/%.bin: FORCE
	$(MAKE) -f makefiles/platforms/coco.mk PRODUCT=$* product

coco/disk-post::
	decb copy -t -0 src/coco/basic/autoexec.bas "$(DISK),AUTOEXEC.BAS"
	decb copy -b -2 $(NEWSLOAD_BIN) "$(DISK),NEWSLOAD.BIN"
	decb copy -b -2 r2r/coco/news3.bin "$(DISK),NEWS3.BIN"
	decb copy -b -2 r2r/coco/news2.bin "$(DISK),NEWS2.BIN"
	decb copy -b -2 r2r/coco/news32.bin "$(DISK),NEWS32.BIN"
endif

########################################
# C16 customization

LDFLAGS_EXTRA_C16 = -C src/c16/c16.cfg

########################################
# Atari, Apple II, C64 and CoCo: they share the client in src/bitmap

# propfont draws the proportional text: https://github.com/nwah/propfont
PROPFONT_COMMIT = 9a67ff0bdbeffa24729103fc79cf9d401bf920cd
PROPFONT_DIR = $(CACHE_DIR)/propfont-$(PROPFONT_COMMIT)
# The Atari has the one with half of the shift tables, which draws 9% slower and takes 2K less
PROPFONT_LIB = $(PROPFONT_DIR)/build/propfont-$(PLATFORM)$(if $(filter atari,$(PLATFORM)),-2k).lib
PROPFONT_URL = https://github.com/nwah/propfont/archive/$(PROPFONT_COMMIT).tar.gz

$(PROPFONT_DIR)/Makefile:
	mkdir -p $(CACHE_DIR)
	curl -sSfL $(PROPFONT_URL) | tar -xz -C $(CACHE_DIR)
	@# The same condition, in a way that older versions of ca65 can read too
	sed 's/\.or \.not COLOR$$/.or COLOR = 0/' $(@D)/src/cc65/propfont.s > $(@D)/propfont.s
	mv $(@D)/propfont.s $(@D)/src/cc65/propfont.s
	touch $@

$(PROPFONT_LIB): | $(PROPFONT_DIR)/Makefile
	$(MAKE) -C $(PROPFONT_DIR) build/$(@F)

# The fonts that only articles have take half the room when they are packed
PACK = python3 src/bitmap/tools/pack.py
PACKED_FONTS = timR10 ncenR10 cherry11 departure11 courR12

# As they are, for the Atari and the C64
PACKED_DIR = $(CACHE_DIR)/packed-fonts
PACKED_FLAGS = --bin-include-dir src/bitmap/fonts --bin-include-dir $(PACKED_DIR)
$(PACKED_DIR)/done: $(PACKED_FONTS:%=src/bitmap/fonts/%.pf) src/bitmap/tools/pack.py
	mkdir -p $(PACKED_DIR)
	$(PACK) $(PACKED_FONTS:%=src/bitmap/fonts/%.pf) $(PACKED_DIR)
	touch $@

########################################
# Atari customization

CFLAGS_EXTRA_ATARI = -Cl
EXTRA_INCLUDE_ATARI = src/atari src/bitmap $(PROPFONT_DIR)/src/cc65
ASFLAGS_EXTRA_ATARI = $(PACKED_FLAGS)
EXTRA_S_DEPS_ATARI = $(PACKED_DIR)/done

EXTRA_C_DEPS_ATARI = $(PROPFONT_LIB)
LIBS_EXTRA_ATARI = $(PROPFONT_LIB)

# The OS puts the 8K bitmap at the top of memory, where cc65 would have its stack: go below
# it and its display list, which start at $A036
LDFLAGS_EXTRA_ATARI = -Wl -D,__RESERVED_MEMORY__=0x1BF0,-D,__STACKSIZE__=0x200 \
  -m $(OBJ_DIR)/news.map

# In front of the program goes a part that turns off BASIC before the rest loads
atari/executable-post::
	cl65 -t none -o $(OBJ_DIR)/nobasic.xex src/atari/loader/nobasic.s
	cat $(OBJ_DIR)/nobasic.xex $(EXECUTABLE) > $(OBJ_DIR)/whole.xex
	mv $(OBJ_DIR)/whole.xex $(EXECUTABLE)

########################################
# Apple II customization

CFLAGS_EXTRA_APPLE2 = -Cl
EXTRA_INCLUDE_APPLE2 = src/apple2 src/bitmap $(PROPFONT_DIR)/src/cc65
EXTRA_C_DEPS_APPLE2 = $(PROPFONT_LIB)
LIBS_EXTRA_APPLE2 = $(PROPFONT_LIB)

# The program goes above the hi-res page, and up to ProDOS. propfont.cfg gives it more zero page.
LDFLAGS_EXTRA_APPLE2 = -C $(PROPFONT_DIR)/src/apple2/propfont.cfg --start-addr 0x4000 \
  -Wl -D,__HIMEM__=0xBF00,-D,__STACKSIZE__=0x400 -m $(OBJ_DIR)/news.map

# The screen has 7 pixels in a byte, so the fonts have to be converted
APPLE2_FONTS = $(CACHE_DIR)/apple2-fonts
ASFLAGS_EXTRA_APPLE2 = --bin-include-dir $(APPLE2_FONTS)
EXTRA_S_DEPS_APPLE2 = $(APPLE2_FONTS)/done
$(APPLE2_FONTS)/done: $(wildcard src/bitmap/fonts/*.pf) | $(PROPFONT_DIR)/Makefile
	mkdir -p $(APPLE2_FONTS)
	for f in $(wildcard src/bitmap/fonts/*.pf); do \
	  python3 $(PROPFONT_DIR)/tools/pf7.py $$f $(APPLE2_FONTS)/$$(basename $$f) || exit 1; \
	done
	touch $@

########################################
# C64 customization

CFLAGS_EXTRA_C64 = -Cl
EXTRA_INCLUDE_C64 = src/c64 src/bitmap $(PROPFONT_DIR)/src/cc65
ASFLAGS_EXTRA_C64 = $(PACKED_FLAGS)
EXTRA_S_DEPS_C64 = $(PACKED_DIR)/done
EXTRA_C_DEPS_C64 = $(PROPFONT_LIB)
LIBS_EXTRA_C64 = $(PROPFONT_LIB)

# The program can go up to the screen's colors, as BASIC is off and the bitmap is under the
# KERNAL. propfont.cfg gives it more zero page.
LDFLAGS_EXTRA_C64 = -C $(PROPFONT_DIR)/src/c64/propfont.cfg \
  -Wl -D,__HIMEM__=0xCC00,-D,__STACKSIZE__=0x400 -m $(OBJ_DIR)/news.map

c64/r2r-post::
	python3 src/c64/make_d64.py r2r/c64/news.d64 "FUJINEWS" NEWS=$(EXECUTABLE)

########################################
# CoCo customization for the programs with proportional fonts

ifneq ($(COCO_BITMAP),)
PROPFONT_COCO3 = $(PROPFONT_DIR)-coco3
PROPFONT_COCO = $(if $(filter news3,$(PRODUCT)),$(PROPFONT_COCO3),$(PROPFONT_DIR))
# There is one without tables, which is a little slower and takes 1.75K less
PROPFONT_COCO_NAME = propfont-coco$(if $(filter news32,$(PRODUCT)),-0k)
PROPFONT_COCO_LIB = $(PROPFONT_COCO)/build/lib$(PROPFONT_COCO_NAME).a

$(PROPFONT_DIR)/build/lib$(PROPFONT_COCO_NAME).a: | $(PROPFONT_DIR)/Makefile
	$(MAKE) -C $(PROPFONT_DIR) build/$(@F)

# propfont draws in the CoCo 2's 256x192. The patch makes that the CoCo 3's 320x192.
$(PROPFONT_COCO3)/build/libpropfont-coco.a: src/coco3/propfont-320.patch | $(PROPFONT_DIR)/Makefile
	rm -rf $(PROPFONT_COCO3)
	mkdir -p $(PROPFONT_COCO3)
	cp -R $(PROPFONT_DIR)/Makefile $(PROPFONT_DIR)/src $(PROPFONT_COCO3)
	patch -d $(PROPFONT_COCO3) -p1 < $<
	$(MAKE) -C $(PROPFONT_COCO3) TARGET=coco

EXTRA_INCLUDE_COCO = $(SRC_DIRS) src/bitmap/cmoc/include \
  $(PROPFONT_COCO)/src/cmoc
EXTRA_C_DEPS_COCO = $(PROPFONT_COCO_LIB)
LIBS_EXTRA_COCO = -L$(PROPFONT_COCO)/build -l$(PROPFONT_COCO_NAME)

# The fonts by columns
COCO_FONTS = $(CACHE_DIR)/coco-fonts
EXTRA_ASM_DEPS_COCO = $(COCO_FONTS)/done
$(COCO_FONTS)/done: $(wildcard src/bitmap/fonts/*.pf) src/bitmap/tools/pack.py | $(PROPFONT_DIR)/Makefile
	mkdir -p $(COCO_FONTS)
	for f in $(wildcard src/bitmap/fonts/*.pf); do \
	  python3 $(PROPFONT_DIR)/tools/pfcol.py $$f $(COCO_FONTS)/$$(basename $$f) || exit 1; \
	done
	$(PACK) $(PACKED_FONTS:%=$(COCO_FONTS)/%.pf) $(COCO_FONTS)
	touch $@
endif
